"""Compare photo-reading (OCR) setups on ONE real photo, against facts you know are on it.

Usage (project root, venv active):
  PYTHONPATH=src python evals/ocr_probe.py private/my_letter.jpg \
      --expect "14 november 2025" "april 2025" "4868.22.369.F.01.5240" "82"

Runs every model whole-page and in strips, prints which expected facts each setup read
correctly, plus time and cost. Full transcriptions go to private/probe/ (git-ignored,
because a real letter holds personal data).
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from decoder.extract import ocr  # noqa: E402
from run_eval import cost  # noqa: E402

MODELS = ["zai-org/GLM-5.3-Flash", "google/gemma-3-27b-it", "nvidia/Nemotron-3.5-Super-VL",
          "MiniMaxAI/MiniMax-M3.1-Flash", "Qwen/Qwen3.8-27B"]


def squash(s: str) -> str:
    """Compare ignoring spaces, case and the dot/space difference inside reference numbers."""
    return re.sub(r"[\s.]", "", s.lower())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("--expect", nargs="+", required=True, help="exact facts printed on the letter")
    p.add_argument("--models", nargs="+", default=MODELS)
    p.add_argument("--tiles", nargs="+", type=int, default=[1, 3])
    args = p.parse_args()

    out_dir = Path("private/probe")
    out_dir.mkdir(parents=True, exist_ok=True)
    combos = [(m, t) for m in args.models for t in args.tiles]

    def run(combo):
        m, t = combo
        t0 = time.perf_counter()
        try:
            r = ocr(Path(args.image), model=m, tiles=t)
        except Exception as e:
            return m, t, None, f"{type(e).__name__}: {e}"[:120], 0.0, 0.0
        text = r["text"] or ""
        (out_dir / f"{m.replace('/', '__')}_tiles{t}.txt").write_text(text)
        return m, t, text, None, time.perf_counter() - t0, cost(m, r["usage"])

    print(f"Reading {args.image} with {len(combos)} setups…\n")
    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(run, combos))

    want = [(e, squash(e)) for e in args.expect]
    print(f"{'model':<30}{'strips':>7}{'facts':>8}{'sec':>7}{'$/1k':>8}   missed")
    rows = []
    for m, t, text, err, secs, usd in results:
        if err:
            print(f"{m.split('/')[-1]:<30}{t:>7}{'ERR':>8}   {err}")
            continue
        hay = squash(text)
        missed = [e for e, s in want if s not in hay]
        hits = len(want) - len(missed)
        rows.append((hits, -usd, m, t))
        print(f"{m.split('/')[-1]:<30}{t:>7}{hits:>5}/{len(want):<2}{secs:>7.1f}{usd*1000:>8.2f}   {', '.join(missed) or '—'}")
    if rows:
        hits, _, m, t = max(rows)
        print(f"\nBest: {m} with {t} strip(s), {hits}/{len(want)} facts. "
              f"To use it, set OCR_MODEL={m} and OCR_TILES={t} in .env")
    print(f"Transcriptions saved in {out_dir}/ (kept out of git).")


if __name__ == "__main__":
    main()
