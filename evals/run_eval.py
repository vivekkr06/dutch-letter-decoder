"""Run the eval: OCR models x extraction models x letters -> scores, cost, latency.

Usage (from the project root, venv active):
  PYTHONPATH=src python evals/run_eval.py --quick          # 1 OCR x 2 extract models, ~ $0.02
  PYTHONPATH=src python evals/run_eval.py                  # default grid, ~ $0.15-0.30
  PYTHONPATH=src python evals/run_eval.py --repeats 3      # same, 3 runs per letter for stable numbers
  Append :nothink to a model ID to turn its reasoning off (e.g. nvidia/Nemotron-3_5-Lightning:nothink)
  PYTHONPATH=src python evals/run_eval.py --ocr-models google/gemma-3-27b-it --extract-models openai/gpt-oss-120b

OCR results are cached in evals/cache/, so re-running extraction is cheap.
Outputs: evals/results/raw.jsonl (incl. each model's raw answer), summary.csv, ocr.csv, chart.png
"""
from __future__ import annotations

import argparse
import difflib
import json
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from decoder.extract import analyse, ocr
from decoder.grounding import ground, norm

ROOT = Path(__file__).parent
LETTERS = ROOT / "letters"
CACHE = ROOT / "cache"
RESULTS = ROOT / "results"

# USD per 1M tokens (input, output) from the Token Factory catalog, 2026-11-25. Re-check before publishing.
PRICES = {
    "google/gemma-3-27b-it": (0.10, 0.30),
    "zai-org/GLM-5.3-Flash": (0.15, 0.50),
    "MiniMaxAI/MiniMax-M3.1-Flash": (0.15, 0.60),
    "nvidia/Nemotron-3.5-Super-VL": (0.30, 0.90),
    "Qwen/Qwen3.8-27B": (0.45, 3.00),
    "nvidia/Nemotron-3_5-Lightning": (0.06, 0.24),
    "Qwen/Qwen3-30B-A3B-Instruct-2507": (0.10, 0.30),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "deepseek-ai/DeepSeek-V4.1-Flash-1017": (0.30, 1.20),
}
DEFAULT_OCR = ["google/gemma-3-27b-it", "zai-org/GLM-5.3-Flash"]
DEFAULT_EXTRACT = ["Qwen/Qwen3-30B-A3B-Instruct-2507",
                   "openai/gpt-oss-120b", "deepseek-ai/DeepSeek-V4.1-Flash-1017"]


class Budget:
    def __init__(self, limit: float):
        self.limit, self.spent, self.lock = limit, 0.0, threading.Lock()

    def add(self, usd: float):
        with self.lock:
            self.spent += usd
            if self.spent > self.limit:
                raise RuntimeError(f"Budget of ${self.limit:.2f} exceeded (spent ${self.spent:.4f}). "
                                   "Raise it with --budget if intended.")


def cost(model: str, usage: dict) -> float:
    pin, pout = PRICES.get(model.removesuffix(":nothink"), (0, 0))
    return (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1e6


def slug(model: str) -> str:
    return model.replace("/", "__")


# ---------------- Stage A: OCR (cached) ----------------
def run_ocr(model: str, letter: Path, budget: Budget) -> dict:
    cache = CACHE / slug(model) / f"{letter.name}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    try:
        r = ocr(letter / "letter.jpg", model=model)
        usd = cost(model, r["usage"])
        budget.add(usd)
        rec = {"text": r["text"], "latency_s": r["latency_s"], "usd": usd, "error": None}
    except RuntimeError:
        raise
    except Exception as e:  # keep going, record the failure
        rec = {"text": "", "latency_s": None, "usd": 0.0, "error": f"{type(e).__name__}: {e}"[:300]}
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not rec["error"]:
        cache.write_text(json.dumps(rec, ensure_ascii=False))
    return rec


def ocr_similarity(pred: str, truth: str) -> float:
    a, b = norm(pred).split(), norm(truth).split()
    return difflib.SequenceMatcher(None, a, b).ratio()


# ---------------- Stage B: extraction + scoring ----------------
def date_f1(pred: set, gold: set) -> float:
    tp = len(pred & gold)
    prec = tp / len(pred) if pred else (1.0 if not gold else 0.0)
    rec = tp / len(gold) if gold else (1.0 if not pred else 0.0)
    return 0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec)


def score(raw, clean, flags, exp: dict, ocr_text: str) -> dict:
    dates_pred = {d.date for d in raw.deadlines}
    dates_exp = {d["date"] for d in exp["deadlines"]}
    f1 = date_f1(dates_pred, dates_exp)
    f1_guarded = date_f1({d.date for d in clean.deadlines}, dates_exp)

    exp_amounts = exp["amounts"]
    pred_amounts = [a.value for a in raw.amounts]
    wrong_amounts = [v for v in pred_amounts if not any(abs(v - e) < 0.011 for e in exp_amounts)]
    key = exp.get("key_amount")
    key_ok = True if key is None else any(abs(v - key) < 0.011 for v in pred_amounts)

    gl_pred = " ".join(norm(g.dutch) for g in raw.glossary)
    gl_exp = exp.get("glossary_should_include", [])
    gl_recall = sum(norm(t) in gl_pred for t in gl_exp) / len(gl_exp) if gl_exp else 1.0

    # legal-term check: 'complaint' used for bezwaar/beroep
    english = norm(raw.summary_en + " " + " ".join(a.step + " " + (a.how or "") for a in raw.actions)
                   + " " + " ".join(d.what for d in raw.deadlines))
    letter_n = norm(ocr_text)
    legal_error = ("complaint" in english and "klacht" not in letter_n
                   and ("bezwaar" in letter_n or "beroep" in letter_n))

    invented = sum(1 for f in flags if f.get("severity", "high") == "high")
    minor = len(flags) - invented
    checks = {
        "type_ok": raw.letter_type in exp["letter_type_accept"],
        "urgency_ok": raw.urgency in exp["urgency_accept"],
        "deadline_f1": round(f1, 3),
        "key_amount_ok": key_ok,
        "no_wrong_amounts": not wrong_amounts,
        "glossary_recall": round(gl_recall, 3),
        "no_legal_term_error": not legal_error,
        "no_invented_details": invented == 0,
    }
    overall = statistics.mean(float(v) for v in checks.values())
    return {**checks, "overall": round(overall, 3), "invented_count": invented,
            "deadline_f1_after_guard": round(f1_guarded, 3), "minor_flags": minor,
            "wrong_amounts": wrong_amounts, "dates_pred": sorted(dates_pred),
            "dates_exp": sorted(dates_exp), "flags": flags}


def run_extract(ocr_model: str, ext_model: str, letter: Path, ocr_rec: dict, budget: Budget, run: int = 0) -> dict:
    exp = json.loads((letter / "expected.json").read_text())
    base = {"letter": letter.name, "run": run, "ocr_model": ocr_model, "extract_model": ext_model,
            "ocr_usd": ocr_rec["usd"], "ocr_latency_s": ocr_rec["latency_s"]}
    if ocr_rec["error"]:
        return {**base, "error": "OCR failed: " + ocr_rec["error"], "overall": 0.0, "valid_json": False}
    t0 = time.perf_counter()
    try:
        raw, meta = analyse(ocr_rec["text"], model=ext_model)
        usd = cost(ext_model, meta["usage"])
        budget.add(usd)
        clean, flags = ground(raw, ocr_rec["text"])
        s = score(raw, clean, flags, exp, ocr_rec["text"])
        return {**base, **s, "valid_json": True, "extract_usd": usd, "model_output": raw.model_dump(),
                "extract_latency_s": meta["latency_s"], "retries": meta.get("retries", 0), "error": None}
    except RuntimeError:
        raise
    except Exception as e:
        return {**base, "error": f"{type(e).__name__}: {e}"[:300], "overall": 0.0, "valid_json": False,
                "extract_latency_s": round(time.perf_counter() - t0, 2), "extract_usd": 0.0}


# ---------------- reporting ----------------
def summarise(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r["ocr_model"], r["extract_model"]), []).append(r)
    out = []
    for (om, em), rs in groups.items():
        ok = [r for r in rs if r.get("valid_json")]
        mean = lambda k: round(statistics.mean(float(r.get(k, 0)) for r in rs), 3)
        lat = [(r.get("ocr_latency_s") or 0) + (r.get("extract_latency_s") or 0) for r in ok]
        per_run = {}
        for r in rs:
            per_run.setdefault(r.get("run", 0), []).append(float(r.get("overall", 0)))
        run_scores = [statistics.mean(v) for v in per_run.values()]
        out.append({
            "ocr_model": om, "extract_model": em, "letters": len(rs),
            "overall": mean("overall"),
            "overall_min_run": round(min(run_scores), 3), "overall_max_run": round(max(run_scores), 3),
            "failed": len(rs) - len(ok), "retries": sum(r.get("retries", 0) for r in ok),
            "valid_json": round(len(ok) / len(rs), 3),
            "type_ok": mean("type_ok"), "urgency_ok": mean("urgency_ok"),
            "deadline_f1": mean("deadline_f1"), "deadline_f1_after_guard": mean("deadline_f1_after_guard"),
            "key_amount_ok": mean("key_amount_ok"),
            "no_wrong_amounts": mean("no_wrong_amounts"), "glossary_recall": mean("glossary_recall"),
            "no_legal_term_error": mean("no_legal_term_error"),
            "letters_with_invented_details": sum(1 for r in ok if r.get("invented_count", 0) > 0),
            "minor_glossary_flags": sum(r.get("minor_flags", 0) for r in ok),
            "usd_per_letter": round(statistics.mean((r.get("ocr_usd") or 0) + (r.get("extract_usd") or 0) for r in rs), 6),
            "p50_latency_s": round(statistics.median(lat), 2) if lat else None,
        })
    return sorted(out, key=lambda r: -r["overall"])


def write_csv(path: Path, rows: list[dict]):
    import csv
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def chart(summary: list[dict], path: Path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(matplotlib not installed: skipping chart)")
        return
    fig, ax = plt.subplots(figsize=(9, 5.5))
    for r in summary:
        if r["valid_json"] == 0:
            continue
        x = r["usd_per_letter"] * 1000
        size = 40 + 12 * (r["p50_latency_s"] or 0)
        ax.scatter(x, r["overall"] * 100, s=size, alpha=0.7)
        label = r["extract_model"].split("/")[-1] + "\n(OCR: " + r["ocr_model"].split("/")[-1] + ")"
        ax.annotate(label, (x, r["overall"] * 100), fontsize=7, xytext=(6, 4), textcoords="offset points")
    ax.set_xlabel("Cost (USD per 1,000 letters)")
    ax.set_ylabel("Overall score (%)")
    ax.set_title("Dutch Letter Decoder: quality vs cost per model combo\n(bubble size = median latency)")
    ax.grid(alpha=0.3)
    ax.margins(x=0.25, y=0.12)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    print(f"chart → {path}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ocr-models", nargs="+", default=DEFAULT_OCR)
    p.add_argument("--extract-models", nargs="+", default=DEFAULT_EXTRACT)
    p.add_argument("--letters", nargs="*", help="letter folder names (default: all)")
    p.add_argument("--quick", action="store_true", help="1 OCR model x 2 extract models")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--repeats", type=int, default=1, help="run extraction N times per letter (OCR is reused)")
    p.add_argument("--budget", type=float, default=3.0, help="stop if spend exceeds this (USD)")
    p.add_argument("--results-dir", default="results", help="output folder under evals/ (keep runs apart)")
    args = p.parse_args()

    if args.quick:
        args.ocr_models = args.ocr_models[:1]
        args.extract_models = ["Qwen/Qwen3-30B-A3B-Instruct-2507", "openai/gpt-oss-120b"]
    letters = sorted(d for d in LETTERS.iterdir() if (d / "expected.json").exists())
    if args.letters:
        letters = [d for d in letters if d.name in args.letters]
    budget = Budget(args.budget)
    global RESULTS
    RESULTS = ROOT / args.results_dir
    RESULTS.mkdir(exist_ok=True)

    print(f"{len(letters)} letters × {len(args.ocr_models)} OCR × {len(args.extract_models)} extract models "
          f"(budget ${args.budget:.2f})")

    # Stage A
    ocr_recs, ocr_rows = {}, []
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(run_ocr, m, l, budget): (m, l) for m in args.ocr_models for l in letters}
        for f in as_completed(futs):
            m, l = futs[f]
            rec = f.result()
            ocr_recs[(m, l.name)] = rec
            sim = ocr_similarity(rec["text"], (l / "ground_truth.txt").read_text()) if rec["text"] else 0.0
            ocr_rows.append({"ocr_model": m, "letter": l.name, "similarity": round(sim, 3),
                             "latency_s": rec["latency_s"], "usd": rec["usd"], "error": rec["error"]})
            print(f"  OCR {m.split('/')[-1]:<28} {l.name:<38} sim={sim:.2f}" + (f"  ERR {rec['error']}" if rec["error"] else ""))
    write_csv(RESULTS / "ocr.csv", sorted(ocr_rows, key=lambda r: (r["ocr_model"], r["letter"])))

    # Stage B
    rows = []
    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(run_extract, om, em, l, ocr_recs[(om, l.name)], budget, run)
                for run in range(args.repeats)
                for om in args.ocr_models for em in args.extract_models for l in letters]
        for f in as_completed(futs):
            r = f.result()
            rows.append(r)
            tag = f"ERR {r['error']}" if r.get("error") else f"overall={r['overall']:.2f} invented={r.get('invented_count', 0)}"
            print(f"  EXT {r['extract_model'].split('/')[-1]:<34} {r['letter']:<38} {tag}")

    with (RESULTS / "raw.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    summary = summarise(rows)
    write_csv(RESULTS / "summary.csv", summary)
    chart(summary, RESULTS / "chart.png")

    print(f"\nSpent ≈ ${budget.spent:.4f}\n")
    print(f"{'extract model':<36}{'OCR model':<28}{'score':>6}{'dates':>7}{'+guard':>7}{'invent':>7}{'fail':>5}{'$/1k':>7}{'p50 s':>7}{'run range':>12}")
    for r in summary:
        print(f"{r['extract_model'].split('/')[-1]:<36}{r['ocr_model'].split('/')[-1]:<28}"
              f"{r['overall']*100:>5.0f}%{r['deadline_f1']*100:>6.0f}%{r['deadline_f1_after_guard']*100:>6.0f}%"
              f"{r['letters_with_invented_details']:>7}{r['failed']:>5}"
              f"{r['usd_per_letter']*1000:>7.2f}{(r['p50_latency_s'] or 0):>7.1f}"
              f"{r['overall_min_run']*100:>6.0f}-{r['overall_max_run']*100:.0f}%")
    ocr_by_model = {}
    for r in ocr_rows:
        ocr_by_model.setdefault(r["ocr_model"], []).append(r["similarity"])
    print("\nOCR text similarity to ground truth:")
    for m, v in ocr_by_model.items():
        print(f"  {m:<40} {statistics.mean(v)*100:.0f}%")


if __name__ == "__main__":
    main()
