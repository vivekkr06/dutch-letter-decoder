# Build plan: two weekends

## Weekend 1: core pipeline and evidence
- [ ] **Sat AM**: Nebius API key, run `python -m decoder.cli` against a test image (smoke test)
- [ ] **Sat AM**: Build the eval set: 12–15 synthetic or anonymised letters (Belastingdienst aanslag, gemeente WOZ, zorgverzekeraar, CJIB, DUO, daycare invoice, energy supplier, huurverhoging…) with a hand-written `expected.json` for each
- [ ] **Sat PM**: OCR step: compare 3 vision models on text fidelity
- [ ] **Sun AM**: Extraction step: JSON schema, compare 4 text models on field accuracy
- [ ] **Sun PM**: `evals/run_eval.py` writes `results.csv` (model, field accuracy, $/letter, latency); chart it

## Weekend 2: product and showcase
- [ ] **Sat AM**: Streamlit UI: upload → urgency badge → actions → deadlines → glossary
- [ ] **Sat PM**: .ics export, BSN redaction, disclaimer, source-sentence highlighting
- [ ] **Sun AM**: Deploy (Streamlit Community Cloud or HF Spaces; Netlify front-end later)
- [ ] **Sun PM**: Record the demo, write the README results section, draft 2 LinkedIn posts:
  1. *The product*: "I built a tool that reads Dutch government letters so expats don't miss deadlines"
  2. *The method*: "I tested N open models on real tasks. Here's cost vs. quality" (chart)

## Credit budget (≈ $50)
| Item | Est. |
|---|---|
| Eval runs (15 letters × ~8 models × ~5 iterations) | $5–10 |
| Development and debugging | $5 |
| Public demo traffic | $10–20 |
| Reserve (fine-tune experiment, v2) | $15+ |
