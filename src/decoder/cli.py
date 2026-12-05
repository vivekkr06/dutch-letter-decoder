import argparse
import json
import sys
from pathlib import Path

from .extract import decode

ICON = {"green": "🟢", "orange": "🟠", "red": "🔴"}


def main():
    p = argparse.ArgumentParser(description="Decode a Dutch letter")
    p.add_argument("images", nargs="+", help="photo(s) of one letter, in page order (front, back, …)")
    p.add_argument("--show-ocr", action="store_true", help="print the text read from the photo")
    p.add_argument("--json", action="store_true",
                   help="print one JSON object on stdout (progress goes to stderr); used by the Mac app")
    args = p.parse_args()

    if args.json:
        def progress(stage):
            print(f"PROGRESS {stage}", file=sys.stderr, flush=True)
        try:
            out = decode([Path(i) for i in args.images], progress=progress)
            print(json.dumps({"ok": True, **out}))
        except Exception as e:  # the app shows this message
            print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:600]}))
            sys.exit(1)
        return

    out = decode([Path(i) for i in args.images])
    a = out["analysis"]
    if args.show_ocr:
        print("----- OCR -----\n" + out["ocr_text"] + "\n---------------")
    print(f"\n{ICON[a['urgency']]}  {a['sender']} · {a['letter_type']}\n")
    print(a["summary_en"], "\n")
    for d in a["deadlines"]:
        mark = "" if d.get("verified") else "  ⚠️ check this date"
        print(f"📅 {d['date']}: {d['what']}{mark}")
    for act in a["actions"]:
        print(f"✅ {act['step']}" + (f" ({act['how']})" if act.get("how") else ""))
    print("\n📖 Glossary:")
    for g in a["glossary"]:
        print(f"  {g['dutch']} = {g['english']}: {g['explanation']}")
    if out["flags"]:
        print("\n🛡️  Grounding check removed or flagged:")
        for f in out["flags"]:
            print(f"  - {f['field']}: {f['value']!r} → {f['action']} ({f['reason']})")
    print("\n⏱  metrics:", json.dumps(out["metrics"]))


if __name__ == "__main__":
    main()
