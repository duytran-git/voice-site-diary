"""Dev scoreboard: score all dev scenarios with --ask off and --ask on over several runs.

Usage: .venv/bin/python eval/eval.py --runs 3            (Groq: extracts what is not saved yet)
       .venv/bin/python eval/eval.py --runs 3 --score-only   (no Groq: rescore saved replies)
Raw replies: out/eval/<version>/run<k>/<id>.json (resumable; failed calls go to failures.jsonl).
On Groq's tokens-per-day 429 it waits as long as Groq asks (+30 s) and retries the same
scenario; it gives up after 6 hours of waiting in total (eval/patience.py).
Writes results/dev_scoreboard.md and results/free_text_spotcheck.md.
Reads data/dev_v0.json only.

Per diary: extract -> evidence check (base + equipment rule) = --ask off diary;
questions -> simulated gold answers -> merge = --ask on diary (same extraction).
"""
import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from datetime import date

import prototype_path  # noqa: F401
from answers import merge_answers
from checker import parse_diary
from evidence import check_evidence
from extract import MODEL, PROMPT_VERSION, PROMPTS, ROOT, extract
from followup import build_questions
from metrics import question_stats, score_fabrication, score_values
from missing import find_missing
from patience import GaveUp, Patience, call_patiently, rate_headers
from report import write_scoreboard, write_spotcheck
from simanswers import simulate

DEV = ROOT / "data" / "dev_v0.json"
RUNS_DIR = ROOT / "out" / "eval"
RESULTS = ROOT / "results"


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--runs", type=int, default=3, help="number of runs (default 3)")
    parser.add_argument("--score-only", action="store_true", help="no Groq calls")
    parser.add_argument("--version", default=PROMPT_VERSION, choices=sorted(PROMPTS))
    return parser.parse_args()


def load_scenarios() -> list:
    return json.loads(DEV.read_text())["scenarios"]


def git_commit() -> str:
    """Short HEAD, plus '+dirty' when code or data differ from it."""
    run = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout  # noqa: E731
    dirty = run("status", "--porcelain", "--", "eval", "prototype", "data/dev_v0.json",
                "data/diary_schema_v0.json").strip()
    return run("rev-parse", "--short", "HEAD").strip() + ("+dirty" if dirty else "")


def log_failure(folder, id_: str, error: Exception, quiet: bool = False) -> None:
    """Append one failed call to failures.jsonl, with Groq's rate-limit headers."""
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "run": folder.name, "id": id_,
             "error": type(error).__name__, "message": str(error)[:300],
             "headers": rate_headers(error)}
    with open(folder.parent / "failures.jsonl", "a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    if not quiet:
        print(f"FAILED {folder.name}/{id_}: {entry['error']}", flush=True)


def extract_run(folder, scenarios: list, version: str, patience: Patience) -> None:
    """Save one raw reply per scenario; replies already saved are kept.
    Stops the whole command (sys.exit) when the 6-hour waiting limit is reached."""
    folder.mkdir(parents=True, exist_ok=True)
    for s in scenarios:
        path = folder / f"{s['id']}.json"
        if path.exists():
            continue
        label = f"{folder.name}/{s['id']}"
        log = lambda error, id_=s["id"]: log_failure(folder, id_, error, quiet=True)  # noqa: E731
        try:
            reply = call_patiently(lambda: extract(s["transcript"], version), label, patience, log)
        except GaveUp:
            sys.exit(f"Gave up at {label}: 6 hours of waiting for Groq's daily token limit. "
                     "Saved replies are kept; run the same command again to resume.")
        except Exception as error:  # any other failure: log and go on, a rerun resumes
            log_failure(folder, s["id"], error)
            continue
        path.write_text(reply)
        print(f"saved {path.relative_to(ROOT)}", flush=True)


def check_saved(folders: list, scenarios: list, score_only: bool) -> None:
    missing = [f"{f.name}/{s['id']}" for f in folders for s in scenarios
               if not (f / f"{s['id']}.json").exists()]
    if not missing:
        return
    how = ("run again without --score-only to fetch them" if score_only else
           "Groq calls failed (see out/eval/<version>/failures.jsonl); "
           "run the same command again later to resume")
    sys.exit(f"Missing replies: {', '.join(missing)}\n{how}")


def score_scenario(s: dict, raw: str) -> dict:
    """Both modes for one saved reply."""
    diary = parse_diary(raw)
    invalid = diary is None
    diary = {} if invalid else check_evidence(diary, equipment_rule=True)[0]
    missing = [] if invalid else find_missing(diary)
    questions = build_questions(missing, diary)
    answers = simulate(s, diary, questions)
    merged, _ = merge_answers(diary, answers)
    out = {"invalid": invalid}
    for mode, d, texts in (("off", diary, set()), ("on", merged, {a[2] for a in answers})):
        counts, invented, verdicts = score_values(s, d)
        counts += score_fabrication(d, s["transcript"], texts)
        counts["diaries"] = 1
        out[mode] = (counts, invented, verdicts)
    out["on"][0].update(question_stats(s, diary, questions, missing))
    return out


def score_run(folder, scenarios: list) -> dict:
    run = {"counts": {"off": Counter(), "on": Counter()},
           "invented": {"off": Counter(), "on": Counter()},
           "per_scenario": {}, "verdicts": [], "invalid": 0}
    for s in scenarios:
        result = score_scenario(s, (folder / f"{s['id']}.json").read_text())
        run["invalid"] += result["invalid"]
        run["per_scenario"][s["id"]] = {m: result[m][0] for m in ("off", "on")}
        for mode in ("off", "on"):
            run["counts"][mode] += result[mode][0]
            run["invented"][mode] += result[mode][1]
        run["verdicts"] += [v | {"id": s["id"], "run": folder.name} for v in result["off"][2]]
    return run


def main():
    args = parse_args()
    scenarios = load_scenarios()
    folders = [RUNS_DIR / args.version / f"run{k}" for k in range(1, args.runs + 1)]
    if not args.score_only:
        patience = Patience()
        for folder in folders:
            extract_run(folder, scenarios, args.version, patience)
    check_saved(folders, scenarios, args.score_only)
    runs = [score_run(f, scenarios) for f in folders]
    RESULTS.mkdir(exist_ok=True)
    info = {"date": date.today().isoformat(), "version": args.version, "model": MODEL,
            "commit": git_commit(), "invalid": sum(r["invalid"] for r in runs),
            "command": f".venv/bin/python eval/eval.py --runs {args.runs}"}
    write_scoreboard(RESULTS / "dev_scoreboard.md", runs, [s["id"] for s in scenarios], info)
    write_spotcheck(RESULTS / "free_text_spotcheck.md", runs)
    print(f"Wrote results/dev_scoreboard.md and results/free_text_spotcheck.md "
          f"({len(runs)} runs, commit {info['commit']})")


if __name__ == "__main__":
    main()
