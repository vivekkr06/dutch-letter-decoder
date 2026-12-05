# Model evaluation plan

Prices are per 1M tokens (input / output), taken from the Token Factory public catalog on 2026-11-25. Re-check them before running; they change.

## Stage A: OCR (vision)
| Model ID | Price | Why test |
|---|---|---|
| `google/gemma-3-27b-it` | $0.10 / $0.30 | Cheapest vision option; baseline |
| `zai-org/GLM-5.3-Flash` | $0.15 / $0.50 | Cheap, newer |
| `MiniMaxAI/MiniMax-M3.1-Flash` | $0.15 / $0.60 | Cheap, newer |
| `nvidia/Nemotron-3.5-Super-VL` | $0.30 / $0.90 | Dedicated VL model |
| `Qwen/Qwen3.8-27B` | $0.45 / $3.00 | Strong multilingual |

**Metric:** character error rate (CER) against the ground-truth text, plus key-field presence (dates, amounts, kenmerk).

## Stage B: Extraction (text → JSON)
| Model ID | Price | Why test |
|---|---|---|
| `nvidia/Nemotron-3.5-Lightning` | $0.06 / $0.24 | Ultra-cheap floor |
| `Qwen/Qwen3-30B-A3B-Instruct-2507` | $0.10 / $0.30 | Cheap default |
| `openai/gpt-oss-120b` | $0.15 / $0.60 | Strong reasoning, still cheap |
| `deepseek-ai/DeepSeek-V4.1-Flash-1017` | $0.30 / $1.20 | Quality ceiling candidate |

**Metrics per letter:**
- `letter_type` and `urgency` exact match
- `deadlines[].date` exact match
- `amounts[].value` exact match **and** appears verbatim in the OCR text (hallucination check)
- Valid JSON on the first try (yes/no)
- Cost ($) and latency (s)

## Stage C: Pick the mix
Pick the cheapest OCR and extraction combination within 2 percentage points of the best accuracy. Write the trade-off up as a chart (x = $/letter, y = accuracy, bubble = latency). That chart is LinkedIn post #2.

## Optional stretch
LoRA fine-tune a small model on ~200 synthetic letter→JSON pairs. Does it match the big model at a fraction of the cost?
