"""Grounding check: every fact the model returns must be traceable to the letter text.

Prompts reduce hallucinations; this module catches the ones that slip through.
It returns a cleaned analysis plus a list of flags describing what was removed or doubted.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from .schema import LetterAnalysis

MONTHS_NL = ["januari", "februari", "maart", "april", "mei", "juni", "juli",
             "augustus", "september", "oktober", "november", "december"]

# English method words the model may use -> Dutch evidence that must exist in the letter.
METHOD_EVIDENCE = {
    r"bank transfer|transfer|wire|iban|bank account": [r"overmak", r"overboek", r"\biban\b", r"\bnl\d{2}\s?[a-z]{4}", r"t\.n\.v", r"o\.v\.v", r"rekeningnummer", r"bankrekening"],
    r"website|online|internet|portal|www\.": [r"www\.", r"https?://", r"\bonline\b", r"\bdigitaal\b", r"\bmijn [a-z]+"],
    r"digid": [r"digid"],
    r"\bapp\b": [r"\bapp\b"],
    r"phone|call|telephone": [r"\bbel\b", r"telefo", r"\b\d{2,4}[ -]?\d{4,}"],
    r"direct debit|automatic(ally)? (debit|payment|deduct)|incasso": [r"incasso", r"machtiging", r"afschrij", r"automatisch"],
    r"in writing|by post|by mail|by letter|\bform\b":[r"schriftelijk", r"\bpost", r"formulier", r"brief"],
    r"e-?mail": [r"e-?mail", r"@"],
    r"in person|counter|desk|visit": [r"\bbalie\b", r"\bloket\b", r"\bafspraak\b"],
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


# ---------- amounts ----------
def amount_variants(v: float) -> set[str]:
    s = f"{abs(v):.4f}".rstrip("0").rstrip(".")
    ip, _, fp = s.partition(".")
    ints = {ip, f"{int(ip):,}".replace(",", ".")}
    out = set()
    for i in ints:
        if fp:
            for f in {fp, fp.ljust(2, "0")}:
                out |= {f"{i},{f}", f"{i}.{f}"}
        else:
            out |= {i, f"{i},00", f"{i}.00", f"{i},-"}
    return out


def amount_grounded(v: float, text_compact: str) -> bool:
    return any(var in text_compact for var in amount_variants(v))


# ---------- dates ----------
def date_variants(iso: str) -> set[str]:
    d = date.fromisoformat(iso)
    m = MONTHS_NL[d.month - 1]
    out = set()
    for day in {str(d.day), f"{d.day:02d}"}:
        out |= {f"{day} {m} {d.year}", f"{day}-{d.month:02d}-{d.year}", f"{day}-{d.month}-{d.year}",
                f"{day}/{d.month:02d}/{d.year}", f"{day}.{d.month:02d}.{d.year}", f"{day}-{d.month:02d}-{d.year % 100:02d}"}
    return out


NUM_WORDS = {"een": 1, "één": 1, "twee": 2, "drie": 3, "vier": 4, "vijf": 5, "zes": 6, "zeven": 7,
             "acht": 8, "negen": 9, "tien": 10, "twaalf": 12, "veertien": 14, "dertig": 30}


def parse_nl_date(s: str) -> date | None:
    s = norm(s)
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MONTHS_NL) + r")\s+(\d{4})", s)
    if m:
        return date(int(m.group(3)), MONTHS_NL.index(m.group(2)) + 1, int(m.group(1)))
    m = re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", s)
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def letter_date(text: str) -> date | None:
    """Find the letter's own date (Datum / Dagtekening / Factuurdatum line)."""
    for line in text.splitlines():
        if re.search(r"\b(datum|dagtekening|factuurdatum)\b", norm(line)):
            d = parse_nl_date(line)
            if d:
                return d
    return None


_REL = None


def _rel_pattern():
    global _REL
    if _REL is None:
        words = "|".join(sorted({norm(w) for w in NUM_WORDS}, key=len, reverse=True))
        _REL = re.compile(r"binnen\s+(\d+|" + words + r")\s+(dagen|dag|weken|week|maanden|maand)\b")
    return _REL


def letter_relative_deadlines(text: str, base: date) -> set[str]:
    """All dates implied by 'binnen N dagen/weken/maanden' phrases anywhere in the letter."""
    out = set()
    for m in _rel_pattern().finditer(norm(text)):
        d = relative_deadline(m.group(0), base)
        if d:
            out.add(d.isoformat())
    return out


def relative_deadline(sentence: str, base: date) -> date | None:
    """'binnen 14 dagen / zes weken / 1 maand na ...' -> base + period."""
    from datetime import timedelta
    m = _rel_pattern().search(norm(sentence))
    if not m:
        return None
    n = int(m.group(1)) if m.group(1).isdigit() else NUM_WORDS.get(m.group(1), NUM_WORDS.get("één"))
    unit = m.group(2)
    if unit in ("dag", "dagen"):
        return base + timedelta(days=n)
    if unit in ("week", "weken"):
        return base + timedelta(weeks=n)
    import calendar
    y, mo = divmod(base.month - 1 + n, 12)
    year, month = base.year + y, mo + 1
    return date(year, month, min(base.day, calendar.monthrange(year, month)[1]))


def sentence_grounded(sentence: str, text_norm: str, threshold: float = 0.7) -> bool:
    words = [w for w in re.findall(r"[a-z0-9]+", norm(sentence)) if len(w) >= 4]
    if not words:
        return False
    return sum(w in text_norm for w in words) / len(words) >= threshold


# ---------- methods ----------
def clause_grounded(clause: str, text_norm: str, text_digits: str) -> tuple[bool, str]:
    c = norm(clause)
    for url in re.findall(r"(?:https?://)?(?:www\.)?[a-z0-9-]+\.[a-z]{2,}(?:/[^\s)\]]*)?", c):
        core = re.sub(r"^https?://", "", url).removeprefix("www.").rstrip("/.")
        if core.split("/")[0] not in text_norm:
            return False, f"website '{url}' not in letter"
    for phone in re.findall(r"\b\d[\d ]{4,}\d\b", c):
        if _digits(phone) not in text_digits:
            return False, f"number '{phone}' not in letter"
    for pattern, evidence in METHOD_EVIDENCE.items():
        if re.search(pattern, c) and not any(re.search(e, text_norm) for e in evidence):
            return False, f"'{re.search(pattern, c).group()}' not mentioned in letter"
    return True, ""


def split_clauses(how: str) -> list[str]:
    return [p.strip() for p in re.split(r",| or | of |;|\(|\)", how) if p.strip()]


# ---------- glossary ----------
def term_grounded(term: str, text_norm: str) -> bool:
    """Glossary term appears in the letter. Handles split verbs ('over te maken' ~ 'overmaken')
    and short units like m3/kWh."""
    compact = text_norm.replace(" ", "")
    unsplit = re.sub(r"\bte ", "", text_norm).replace(" ", "")
    tokens = re.findall(r"[a-z0-9]+", norm(term))
    return bool(tokens) and all(t in text_norm or t in compact or t in unsplit for t in tokens)


# ---------- main ----------
def ground(analysis: LetterAnalysis, letter_text: str) -> tuple[LetterAnalysis, list[dict]]:
    text_norm = norm(letter_text)
    text_compact = text_norm.replace(" ", "")
    text_digits = _digits(letter_text)
    flags: list[dict] = []
    a = analysis.model_copy(deep=True)

    kept = []
    for amt in a.amounts:
        if amount_grounded(amt.value, text_compact):
            kept.append(amt)
        else:
            flags.append({"field": "amount", "value": amt.value, "action": "removed", "reason": "amount not in letter"})
    a.amounts = kept

    base = letter_date(letter_text)
    implied = letter_relative_deadlines(letter_text, base) if base else set()
    for dl in a.deadlines:
        if any(v in text_norm for v in date_variants(dl.date)):
            dl.verified = True          # the date is written in the letter
            continue
        if dl.date in implied:
            dl.verified = True          # matches a relative deadline in the letter, however the model quoted it
            continue
        computed = relative_deadline(dl.source_text, base) if base else None
        if computed and sentence_grounded(dl.source_text, text_norm):
            if computed.isoformat() == dl.date:
                dl.verified = True      # relative deadline, arithmetic checks out
            else:
                flags.append({"field": "deadline", "value": dl.date, "action": f"corrected to {computed}",
                              "reason": f"relative deadline miscalculated from letter date {base}"})
                dl.date, dl.verified = computed.isoformat(), True
            continue
        dl.verified = False
        flags.append({"field": "deadline", "value": dl.date, "action": "marked unverified",
                      "reason": "date not in letter and could not be recomputed from a relative deadline"})
    a.deadlines.sort(key=lambda d: d.date)

    for act in a.actions:
        if not act.how:
            continue
        good, bad = [], []
        for clause in split_clauses(act.how):
            ok, why = clause_grounded(clause, text_norm, text_digits)
            (good if ok else bad).append((clause, why))
        for clause, why in bad:
            flags.append({"field": "action.how", "value": clause, "action": "removed", "reason": why})
        act.how = ", ".join(c for c, _ in good) or None

    gl = []
    for g in a.glossary:
        if term_grounded(g.dutch, text_norm):
            gl.append(g)
        else:
            flags.append({"field": "glossary", "value": g.dutch, "action": "removed", "reason": "term not in letter"})
    a.glossary = gl

    refs = []
    for r in a.reference_numbers:
        if norm(r).replace(" ", "") in text_compact or (_digits(r) and _digits(r) in text_digits):
            refs.append(r)
        else:
            flags.append({"field": "reference", "value": r, "action": "removed", "reason": "not in letter"})
    a.reference_numbers = refs

    # high = a fact the user could act on wrongly; low = an extra/unmatched glossary term
    for f in flags:
        f["severity"] = "low" if f["field"] == "glossary" else "high"
    return a, flags
