"""Run one prompt version on the R1 + R2 dev scenarios and save each run separately.

Usage: .venv/bin/python prototype/repeat_runs.py v4 1 2 3
Writes prototype/out/versions/<version>/run<k>/r1/<id>.json and .../r2/<id>.json.
Files that already exist are kept, so a stopped run can be resumed.
A failed Groq call (e.g. 429 after the SDK's retries) is logged to
prototype/out/versions/<version>/failures.jsonl and the next call goes ahead.
"""
import json
import sys
import time

from extract import PROMPTS, ROOT, extract
from run_r1 import IDS as R1_IDS
from run_r2 import IDS as R2_IDS

VERSIONS = ROOT / "prototype" / "out" / "versions"


def load_transcripts() -> dict:
    data = json.loads((ROOT / "data" / "dev_v0.json").read_text())
    return {s["id"]: s["transcript"] for s in data["scenarios"]}


def run_once(version: str, run: int, transcripts: dict) -> None:
    for check, ids in (("r1", R1_IDS), ("r2", R2_IDS)):
        folder = VERSIONS / version / f"run{run}" / check
        folder.mkdir(parents=True, exist_ok=True)
        for id_ in ids:
            path = folder / f"{id_}.json"
            if path.exists():
                continue
            try:
                reply = extract(transcripts[id_], version)
            except Exception as error:  # log any failed call and go on with the next one
                log_failure(version, run, check, id_, error)
                continue
            path.write_text(reply)
            print(f"saved {path.relative_to(ROOT)}", flush=True)


def log_failure(version: str, run: int, check: str, id_: str, error: Exception) -> None:
    """Append one failed call to failures.jsonl (one JSON object per line)."""
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "run": run, "check": check, "id": id_,
             "error": type(error).__name__, "status": getattr(error, "status_code", None),
             "message": str(error)[:300]}
    with open(VERSIONS / version / "failures.jsonl", "a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    print(f"FAILED run{run}/{check}/{id_}: {entry['error']} {entry['status']}", flush=True)


def main():
    version, runs = sys.argv[1], [int(n) for n in sys.argv[2:]]
    if version not in PROMPTS:
        sys.exit(f"Unknown version {version!r}; known: {', '.join(PROMPTS)}")
    transcripts = load_transcripts()
    for run in runs:
        run_once(version, run, transcripts)


if __name__ == "__main__":
    main()
