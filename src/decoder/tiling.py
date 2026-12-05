"""Read a letter photo in overlapping horizontal strips.

Vision models shrink big images internally, so the small print on a phone photo of an
A4 letter loses detail and the model fills gaps with plausible-but-wrong digits
(e.g. 2025 -> 2023). Cutting the page into strips keeps each strip's text large.
"""
from __future__ import annotations

import difflib
import re
import tempfile
from pathlib import Path

from PIL import Image, ImageOps


def split_strips(image_path: Path, n: int, overlap: float = 0.12) -> list[Path]:
    """Cut the image into n horizontal strips that overlap by `overlap` of a strip's height."""
    im = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    w, h = im.size
    step = h / n
    pad = int(step * overlap)
    out = []
    tmpdir = Path(tempfile.mkdtemp(prefix="letter-strips-"))
    for i in range(n):
        top = max(0, int(i * step) - pad)
        bottom = min(h, int((i + 1) * step) + pad)
        p = tmpdir / f"strip{i + 1}.jpg"
        im.crop((0, top, w, bottom)).save(p, quality=92)
        out.append(p)
    return out


def _norm(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip().lower()


def merge_texts(parts: list[str], max_overlap: int = 10) -> str:
    """Join strip transcriptions, dropping lines repeated because the strips overlap.
    A line cut in half at a strip edge is matched fuzzily."""
    def similar(a: str, b: str) -> bool:
        a, b = _norm(a), _norm(b)
        if a.startswith(b) or b.startswith(a):  # one copy was cut off at the strip edge
            return min(len(a), len(b)) >= 6
        return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8

    merged: list[str] = []
    for part in parts:
        lines = part.splitlines()
        prev_idx = [i for i, l in enumerate(merged) if l.strip()][-max_overlap:]
        nxt_idx = [i for i, l in enumerate(lines) if l.strip()][:max_overlap]
        drop_until = 0
        for k in range(min(len(prev_idx), len(nxt_idx)), 0, -1):
            pairs = list(zip(prev_idx[-k:], nxt_idx[:k]))
            if all(similar(merged[a], lines[b]) for a, b in pairs):
                for a, b in pairs:  # keep the more complete copy of each line
                    if len(lines[b].strip()) > len(merged[a].strip()):
                        merged[a] = lines[b]
                drop_until = nxt_idx[k - 1] + 1
                break
        merged.extend(lines[drop_until:])
    return "\n".join(merged).strip()
