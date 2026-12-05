# Evals

13 fictional letters (all senders, people and numbers are made up and every letter is marked VOORBEELD).
Regenerate with `python evals/generate_letters.py`.

```
evals/letters/<id>/letter.jpg      phone-photo style image
evals/letters/<id>/expected.json   ground truth
```

## expected.json fields
| Field | Used to score |
|---|---|
| `letter_type_accept`, `urgency_accept` | classification (list = any of these is correct) |
| `deadlines[].date` | exact-match date extraction, incl. computed relative deadlines |
| `amounts`, `key_amount` | every extracted amount must be in this list (hallucination check) |
| `allowed_methods` | any action "how" outside this list is an invented detail |
| `glossary_should_include` | recall of important jargon |
| `traps` | what the letter is designed to test |

## Coverage
| # | Letter | Main trap |
|---|---|---|
| 001 | Municipal tax + WOZ | 3 deadlines, bezwaar = objection |
| 002 | Tax return invitation | no amounts at all |
| 003 | Traffic fine | beroep = appeal, 2 deadlines |
| 004 | Payment reminder | relative deadline (14 days), blurry, red |
| 005 | Health insurer deductible | no action needed → green |
| 006 | Childcare allowance | money TO user, per month, BSN redaction |
| 007 | Rent increase | paying = accepting |
| 008 | Daycare invoice | bank transfer IS correct here |
| 009 | Energy tariffs | no deadline at all, rotated |
| 010 | Parking permit | exactly 14 days → red boundary |
| 011 | Student debt | monthly vs total amount |
| 012 | Tax refund | refund, numeric date, relative deadline |
| 013 | Debt collector | numeric date, worst photo, right to dispute |

## Running the eval
```bash
PYTHONPATH=src python evals/run_eval.py --quick   # 1 OCR × 2 extraction models, ≈ $0.02
PYTHONPATH=src python evals/run_eval.py           # 3 OCR × 4 extraction models, ≈ $0.15–0.30
```
Photo-reading results are cached in `evals/cache/`, so re-runs only pay for extraction. A `--budget` guard (default $3) stops the run if spend goes over.

Outputs in `evals/results/`: `summary.csv` (one row per model combo), `raw.jsonl` (every letter, with grounding flags), `ocr.csv` (photo-reading accuracy), `chart.png` (quality vs cost).

**Score** = mean of 8 checks: letter type, urgency, deadline F1, key amount found, no wrong amounts, glossary recall, no legal-term error (e.g. bezwaar → "complaint"), no invented details.
`deadline_f1_after_guard` shows the same deadline score after the grounding check has corrected miscalculated relative deadlines.
