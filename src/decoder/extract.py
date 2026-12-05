"""Two-step pipeline: image -> Dutch text -> structured English analysis."""
import json
import re
from pathlib import Path

import openai
from pydantic import ValidationError

from . import config
from .client import chat, vision
from .grounding import ground
from .schema import LetterAnalysis

OCR_PROMPT = (
    "Transcribe ALL text in this Dutch letter exactly as written, in Dutch. "
    "Keep line breaks, dates, amounts and reference numbers verbatim. "
    "Do not translate or summarise. Output only the transcription."
)

EXTRACT_SYSTEM = (
    "You help English-speaking expats in the Netherlands understand official Dutch letters. "
    "Given the Dutch text, return ONLY a JSON object matching this JSON schema:\n"
    f"{json.dumps(LetterAnalysis.model_json_schema())}\n\n"
    "Rules:\n"
    "1. Only use dates, amounts, payment methods, websites and phone numbers that literally "
    "appear in the text. Never add a method the letter does not mention (e.g. do not add "
    "'bank transfer' unless the letter says so). If the letter gives no method, set how=null.\n"
    "2. If a deadline is relative (e.g. 'binnen 14 dagen na dagtekening', 'binnen zes weken'), "
    "compute the exact date from the letter's date and quote the relative sentence in source_text.\n"
    "3. Urgency, judged from the letter's date: red = a required action is due within 14 days "
    "or something is overdue; orange = a required action has a later deadline; "
    "green = no action is required (information, automatic payment, optional objection only).\n"
    "4. Use these legal translations exactly: bezwaar (maken) = objection (never 'complaint'); "
    "beroep = appeal; klacht = complaint; kwijtschelding = waiver (remission) of tax; "
    "aanmaning = payment reminder (formal); dwangbevel = enforcement order; "
    "beschikking = (formal) decision; aanslag = tax assessment; toeslag = allowance (benefit).\n"
    "5. List deadlines in chronological order, earliest first.\n"
    "6. Include 2-5 glossary terms a newcomer would not know, preferring terms that carry "
    "legal or financial consequences.\n"
    "7. The text may hold several pages of ONE letter, separated by lines like '=== Pagina 2 van 2 ==='. "
    "Read them together: deadlines, terms and rights are often on the back page. "
    "The letter's own date is on the first page."
)


def _bsn_valid(digits: str) -> bool:
    """Dutch 'elfproef': BSN is valid if weighted sum (9..2, -1) is divisible by 11."""
    weights = [9, 8, 7, 6, 5, 4, 3, 2, -1]
    total = sum(int(d) * w for d, w in zip(digits, weights))
    return total % 11 == 0 and total != 0


BSN_CANDIDATE = re.compile(r"\b\d{9}\b")


def redact(text: str) -> str:
    """Mask only 9-digit numbers that pass the BSN checksum (fewer false positives)."""
    return BSN_CANDIDATE.sub(lambda m: "[BSN-REDACTED]" if _bsn_valid(m.group()) else m.group(), text)


STRIP_PROMPT = (
    "This image is horizontal strip {i} of {n} cut from a photo of one Dutch letter. "
    "Transcribe ALL text visible in this strip exactly as written, in Dutch, top to bottom. "
    "Keep line breaks, dates, amounts and reference numbers verbatim; copy digits exactly. "
    "A line cut off at the top or bottom edge: transcribe what is readable. "
    "Do not translate, summarise or guess. Output only the transcription."
)


def ocr(image_path: Path, model: str = config.OCR_MODEL, tiles: int = config.OCR_TILES) -> dict:
    """Read the photo. tiles=1: whole image; tiles>1: overlapping strips read separately
    (sharper small print), merged; usage and latency are summed over strips."""
    if tiles <= 1:
        return vision(model, OCR_PROMPT, image_path)
    from concurrent.futures import ThreadPoolExecutor
    from .tiling import merge_texts, split_strips
    strips = split_strips(image_path, tiles)
    with ThreadPoolExecutor(len(strips)) as ex:
        results = list(ex.map(lambda ip: vision(model, STRIP_PROMPT.format(i=ip[0] + 1, n=len(strips)), ip[1]),
                              enumerate(strips)))
    for p in strips:
        p.unlink(missing_ok=True)
    usage = {k: sum((r["usage"] or {}).get(k, 0) or 0 for r in results)
             for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
    return {"text": merge_texts([r["text"] or "" for r in results]), "usage": usage,
            # strips run in parallel, so wall time is the slowest strip
            "latency_s": max(r["latency_s"] for r in results), "tiles": len(strips)}


def analyse(dutch_text: str, model: str = config.EXTRACT_MODEL) -> tuple[LetterAnalysis, dict]:
    """Extract with one automatic retry (double token budget) if the answer is empty,
    cut off, or not valid JSON. Usage and latency are summed over attempts."""
    messages = [{"role": "system", "content": EXTRACT_SYSTEM}, {"role": "user", "content": dutch_text}]
    attempts, last_err = [], None
    for attempt in range(2):
        max_tokens = config.MAX_OUTPUT_TOKENS * (attempt + 1)
        try:
            result = chat(model, messages, max_tokens=max_tokens, response_format={"type": "json_object"})
        except openai.BadRequestError:  # model doesn't support JSON mode: plain output
            result = chat(model, messages, max_tokens=max_tokens)
        attempts.append(result)
        try:
            if not result["text"]:
                raise ValueError(f"empty answer (finish_reason={result.get('finish_reason')})")
            analysis = LetterAnalysis.model_validate_json(_json_block(result["text"]))
            break
        except (ValueError, ValidationError) as e:
            last_err = e
    else:
        raise last_err
    usage = {k: sum(a["usage"].get(k, 0) or 0 for a in attempts)
             for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
    meta = {**result, "usage": usage, "latency_s": round(sum(a["latency_s"] for a in attempts), 2),
            "retries": len(attempts) - 1}
    analysis.deadlines.sort(key=lambda d: d.date)  # belt and braces for rule 5
    return analysis, meta


def _json_block(text: str) -> str:
    """Take the outermost {...} so reasoning text or ``` fences don't break parsing."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model output")
    return text[start:end + 1]


PAGE_MARK = "=== Pagina {i} van {n} ==="


def read_pages(image_paths: list[Path]) -> dict:
    """Read every page (in parallel) and join them in order with page markers."""
    if len(image_paths) == 1:
        return ocr(image_paths[0])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(len(image_paths), 6)) as ex:
        pages = list(ex.map(ocr, image_paths))
    n = len(pages)
    text = "\n\n".join(PAGE_MARK.format(i=i + 1, n=n) + "\n" + (p["text"] or "") for i, p in enumerate(pages))
    usage = {k: sum((p["usage"] or {}).get(k, 0) or 0 for p in pages)
             for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
    return {"text": text, "usage": usage, "latency_s": max(p["latency_s"] for p in pages), "pages": n}


def decode(image_paths, progress=lambda stage: None) -> dict:
    """Decode a letter from one photo or several (front, back, extra pages, in order)."""
    paths = [Path(image_paths)] if isinstance(image_paths, (str, Path)) else [Path(p) for p in image_paths]
    progress("ocr")
    o = read_pages(paths)
    progress("extract")
    raw, meta = analyse(o["text"])
    progress("ground")
    clean, flags = ground(raw, o["text"])
    return {
        "ocr_text": redact(o["text"]),
        "analysis": clean.model_dump(),
        "flags": flags,
        "pages": len(paths),
        "models": {"ocr": config.OCR_MODEL, "extract": config.EXTRACT_MODEL},
        "metrics": {"ocr": {k: o[k] for k in ("usage", "latency_s")},
                    "extract": {k: meta[k] for k in ("usage", "latency_s")}},
    }
