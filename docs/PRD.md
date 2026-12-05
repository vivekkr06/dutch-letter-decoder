# PRD: Dutch Letter Decoder (v1)

**Owner:** Vivek Kumar · **Status:** Draft · **Budget:** $50 Nebius Token Factory credit

## 1. Problem
Expats in NL receive official letters in formal Dutch. Literal translation doesn't tell them what the letter *means*, what action it needs, or the deadline. Missed deadlines cost real money (penalties, *aanmaningen*, CJIB surcharges).

## 2. Target user
English-speaking expat / knowledge migrant in NL, 0–5 years in the country, gets 2–5 official letters a month.

## 3. Jobs to be done
- "Tell me in 10 seconds whether this letter is urgent."
- "Tell me exactly what I have to do and by when."
- "Help me understand the jargon so I need this tool less over time."

## 4. Scope v1 (must have)
| # | Feature | Acceptance |
|---|---|---|
| F1 | Upload a photo (JPG/PNG) or PDF | Handles phone photos with mild skew/shadow |
| F2 | Extract the Dutch text | ≥95% of key fields readable on the eval set |
| F3 | Classify sender + letter type + urgency (🟢/🟠/🔴) | ≥90% correct on the eval set |
| F4 | Structured extraction: action items, deadlines, amounts, reference numbers | Deadline exact-match ≥90% |
| F5 | Plain-English summary (≤120 words) | Human-rated "clear" on ≥4/5 samples |
| F6 | .ics export per deadline | Opens in Apple/Google Calendar |
| F7 | Glossary of detected terms | ≥1 term explained per letter |

## 5. Out of scope (v1)
Drafting replies or *bezwaar* letters (v2), user accounts or history, legal advice.

## 6. Non-functional
- **Privacy:** no persistence of uploads; BSN redaction in logs; EU-hosted inference.
- **Cost:** under €0.01 per letter at the chosen model mix.
- **Latency:** p50 under 8 s end-to-end.
- **Safety:** clear disclaimer that this is not legal or tax advice, plus a link to the official sender.

## 7. Success metrics (showcase)
- Eval report: accuracy / cost / latency across 6+ models
- Live demo URL and a 30–60 s screen recording
- LinkedIn post: engagement, inbound DMs

## 8. Risks
| Risk | Mitigation |
|---|---|
| Wrong deadline leads to user harm | Show the source sentence next to each extracted date; disclaimer |
| Hallucinated amounts | Schema validation; amounts must appear verbatim in the OCR text |
| Real personal data in the repo | Synthetic eval set only; .gitignore on `private/` |
| Credit burn | Cheap-first model routing; cap tokens; cache OCR results |
