# Letter Decoder 🇳🇱📬

**Photograph an official Dutch letter. Get back, in plain English: how urgent it is, what you have to do, by when, and what the Dutch words mean.**

> 🎬 _Demo video: drag `letter_decoder_social.mp4` into this README on GitHub to embed it here._

## The problem

I live in the Netherlands and my Dutch isn't strong. Letters from the Belastingdienst, the gemeente, insurers, landlords and debt collectors are formal, dense and time-sensitive. Google Translate gives you the words but not the meaning: *Is this a bill? A warning? Do I have to reply? By when?*

Every expat here has this problem. I had it too, so I treated it like any product problem:
- **Who:** English-speaking residents who get 2–5 official letters a month.
- **What they need:** is it urgent, what do I do, by when, and what happens if I don't.
- **What "good" means:** never a wrong deadline, never an invented detail.

## What it does

- 🔴🟠🟢 **Urgency at a glance:** "Act within 12 days", "No action needed", "Overdue".
- 📅 **Exact deadlines**, including relative ones like *"binnen zes weken na dagtekening"*, calculated in code from the letter's own date, with one click to **Google Calendar** or Apple Calendar.
- ✅ **What to do and how**, using only the methods the letter mentions.
- 📖 **Dutch terms explained** (*aanmaning, dwangbevel, bezwaar, verzuimboete…*).
- 📄 **Multi-page letters**: front and back together, because deadlines and your rights are often on the back.
- 🛡️ **Checked against the letter**: every date, amount, payment method and reference number is verified against the text of the letter. Anything the AI added is removed or corrected, and shown to you.
- ⚠️ **Low-resolution warning**: compressed photos (e.g. via WhatsApp) can turn 2025 into 2023, so the app warns you.

## How it works

```
photo(s) ──► vision model reads each page ──► Dutch text ──► language model ──► structured JSON
                (GLM-5.3-Flash)                               (gpt-oss-120b)          │
                                                                                      ▼
                         Mac app ◄── cleaned result + flags ◄── grounding check (plain Python)
```

All models are **open-weight models via [Nebius Token Factory](https://tokenfactory.nebius.com)** (EU-hosted, OpenAI-compatible API).

The **grounding check** (`src/decoder/grounding.py`) is the core idea. Prompts reduce hallucinations; code catches the ones that slip through:
- Amounts and dates must appear in the letter (in any Dutch notation).
- Relative deadlines are recalculated from the letter's date. If the model's maths is off, it's corrected.
- Payment methods, websites and phone numbers must be mentioned in the letter.
- Dutch legal terms are pinned: *bezwaar* = objection (never "complaint"), *beroep* = appeal.

## Model evaluation

Rather than pick a model by feel, `evals/` scores every combination on 13 fictional letters × 3 runs:
8 checks per letter (type, urgency, deadline accuracy, key amount, no wrong amounts, glossary, legal terms, no invented details), plus cost and speed.

| Language model + vision model | Score | Answers with invented details | Cost / 1,000 letters | Median time |
|---|---|---|---|---|
| **gpt-oss-120b + GLM-5.3-Flash** ✅ | 97% | **0 of 39** | $1.78 | **9 s** |
| gpt-oss-120b + Gemma 3 27B | 96% | 3 of 39 | $1.13 | 13 s |
| DeepSeek V4.1 Flash + GLM-5.3-Flash | **99%** | 0 of 39 | $5.25 | 35 s |
| Qwen3-30B-A3B + Gemma 3 27B | 89% | 11 of 39 | **$0.47** | 20 s |
| Nemotron 3.5 Lightning (reasoning on) | 22–39% | – | – | 2+ min, most answers empty |

Small test set: treat these as directional, not a benchmark. Total eval cost: under $1.

### What I learned
1. **Prompts don't stop invented facts; code does.** The cheapest model added a payment method that wasn't in the letter in 28% of answers, despite being told not to. The grounding check lifted its deadline accuracy from 88% to 97%.
2. **One setting can flip the conclusion.** With the output-token limit too low, the eventual winner scored 78% (answers cut off). Fixed: 97%.
3. **"Fast" models can be the slowest.** A model marketed as fast reasons by default and often never answered.
4. **The test set was too clean.** Every vision model scored 98% on synthetic letters. My first real letter, compressed by WhatsApp, came back dated 2023 instead of 2025. The original photo was fine. Input quality mattered more than model choice.
5. **Run it more than once.** Three runs per letter separated real differences from noise.

## Run it yourself

```bash
git clone https://github.com/vivekkr06/dutch-letter-decoder.git
cd dutch-letter-decoder
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add your NEBIUS_API_KEY

# decode a letter (one or more pages, in order)
PYTHONPATH=src python -m decoder.cli samples/demo/014_naheffing_p1.jpg samples/demo/014_naheffing_p2.jpg

# run the model evaluation
PYTHONPATH=src python evals/run_eval.py --repeats 3

# compare vision models on one real photo, against facts you know are on it
PYTHONPATH=src python evals/ocr_probe.py private/letter.jpg --expect "14 november 2025" "4868.22.369.F.01.5240"
```

### The Mac app
`app/mac-app/index.html` is a front end for the local pipeline, built as a Claude artifact with the desktop capability. Opened in the Claude desktop app, it installs as a Mac app (own window, Dock icon) and runs the decoder in this folder on your machine. It needs this project, its Python environment and your `.env`.

## Repository layout
```
src/decoder/   pipeline: client, extract (OCR + extraction), grounding check, tiling, CLI
evals/         fictional test letters + answer files, eval runner, OCR probe, letter generator
samples/demo/  high-resolution fictional letters for demos (incl. a two-page letter)
app/mac-app/   the Mac app (HTML)
docs/          PRD, build plan, model-evaluation plan
```

## Privacy
- All test letters are **fictional** and marked VOORBEELD. Real letters belong in `private/`, which git ignores.
- The app never stores letters; temporary files are deleted after each run. 9-digit numbers that pass the BSN checksum are masked in output.
- Inference runs on EU-hosted infrastructure.

## Limitations
- Not legal or tax advice. Always check dates against the letter itself.
- Small print (side columns, reference numbers) is read less reliably than body text; the app tells you to verify reference numbers.
- Evaluated on 13 fictional letters plus a handful of real ones: directional, not a benchmark.

## License
MIT
