"""R1 check: extract 3 dev diaries with Groq and print a result table.

Use --check-only to recheck the saved files without calling Groq.
"""
import json
import sys

from checker import check_quotes, parse_diary
from extract import MODEL, RESPONSE_MODE, ROOT, extract

IDS = ["dev-001", "dev-002", "dev-003"]
OUT = ROOT / "prototype" / "out"
MANUAL = ROOT / "prototype" / "values_ok.json"  # filled in by hand, never overwritten


def load_transcripts() -> dict:
    data = json.loads((ROOT / "data" / "dev_v0.json").read_text())
    # Find the scenario list without depending on its key name.
    scenarios = next(v for v in data.values() if isinstance(v, list))
    return {s["id"]: s["transcript"] for s in scenarios if s["id"] in IDS}


def check_one(text: str, transcript: str) -> tuple[str, str, list]:
    """Return (valid JSON, quotes OK, names of bad blocks) for the table."""
    diary = parse_diary(text)
    if diary is None:
        return "no", "-", []
    try:
        good, total, bad = check_quotes(diary, transcript)
    except NotImplementedError:  # the substring check is not written yet
        return "yes", "TODO", []
    return "yes", f"{good}/{total}", bad


def main():
    transcripts = load_transcripts()
    manual = json.loads(MANUAL.read_text())
    OUT.mkdir(exist_ok=True)
    rows = []
    for id_ in IDS:
        path = OUT / f"{id_}.json"
        if "--check-only" not in sys.argv:
            path.write_text(extract(transcripts[id_]))
        rows.append((id_, *check_one(path.read_text(), transcripts[id_])))

    print(f"Model: {MODEL}   Groq response mode: {RESPONSE_MODE}")
    print("Note: this mode makes 'valid JSON' easier to pass.\n")
    print(f"{'scenario':<11}{'valid JSON':<13}{'quotes OK':<12}values OK (manual)")
    for id_, valid, quotes, _ in rows:
        print(f"{id_:<11}{valid:<13}{quotes:<12}{manual.get(id_) or '-'}")
    for id_, _, _, bad in rows:
        if bad:
            print(f"Bad quotes in {id_}: {', '.join(bad)}")


if __name__ == "__main__":
    main()
