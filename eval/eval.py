"""Dev scoreboard: score all dev scenarios with --ask off and --ask on over several runs.

Usage: .venv/bin/python eval/eval.py --runs 3            (Groq: extracts what is not saved yet)
       .venv/bin/python eval/eval.py --runs 3 --score-only   (no Groq: rescore saved replies)
Raw replies: out/eval/<version>/run<k>/<id>.json (resumable; failed calls go to failures.jsonl).
On Groq's tokens-per-day 429 it waits as long as Groq asks (+30 s) and retries the same
scenario; it gives up after 6 hours of waiting in total (eval/patience.py).
Writes results/dev_scoreboard.md and results/free_text_spotcheck.md.
Reads data/dev_v0.json only, unless --set test.

--set test: the final holdout run (data/holdout/test_v0.json). Start it only through
eval/run_final.py, and only when Duy says so (CLAUDE.md "Final test run"). It refuses to run
unless --runs 1, eval/ prototype/ and the schema are committed, HEAD has a final-* tag and
results/test_scoreboard.md does not exist yet. Output: out/eval_test/, results/test_*.md.
--dry-run: checks paths and flags, and that every must_not_ask phrase of the set maps in
NOT_ASK; from the data file it keeps only those phrase keys (text before "("). No Groq calls.

Per diary: extract -> evidence check (base + equipment rule) = --ask off diary;
questions -> simulated gold answers -> merge = --ask on diary (same extraction).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from datetime import date

from dotenv import load_dotenv

import prototype_path  # noqa: F401
from answers import merge_answers
from checker import parse_diary
from evidence import check_evidence
from extract import MODEL, PROMPT_VERSION, PROMPTS, ROOT, extract
from followup import build_questions
from metrics import (answered_paths, find_guesses, guess_counts, question_stats,
                     score_fabrication, score_values, unmapped_phrases, unscored_phrases)
from run_r2 import phrase
from missing import find_missing
from patience import GaveUp, Patience, call_patiently, rate_headers
from report import write_scoreboard, write_spotcheck
from simanswers import simulate

RESULTS = ROOT / "results"
SCHEMA = ROOT / "data" / "diary_schema_v0.json"
# Per set: data file, raw-reply folder, scoreboard, spot-check file, scoreboard title.
SETS = {
    "dev": {"data": ROOT / "data" / "dev_v0.json", "runs_dir": ROOT / "out" / "eval",
            "scoreboard": RESULTS / "dev_scoreboard.md",
            "spotcheck": RESULTS / "free_text_spotcheck.md", "title": "Dev scoreboard"},
    "test": {"data": ROOT / "data" / "holdout" / "test_v0.json",
             "runs_dir": ROOT / "out" / "eval_test",
             "scoreboard": RESULTS / "test_scoreboard.md",
             "spotcheck": RESULTS / "test_free_text_spotcheck.md", "title": "Test scoreboard (final)"},
}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--runs", type=int, default=3, help="number of runs (default 3)")
    parser.add_argument("--score-only", action="store_true", help="no Groq calls")
    parser.add_argument("--version", default=PROMPT_VERSION, choices=sorted(PROMPTS))
    parser.add_argument("--set", default="dev", choices=sorted(SETS), help="dev (default) or test")
    parser.add_argument("--dry-run", action="store_true",
                        help="check paths, flags and must_not_ask phrases only")
    return parser.parse_args(argv)


def load_scenarios(path) -> list:
    return json.loads(path.read_text())["scenarios"]


def must_not_ask_keys(path) -> set:
    """Only the must_not_ask phrase keys of a data file; nothing else is kept or printed."""
    return {phrase(t) for s in json.loads(path.read_text())["scenarios"] for t in s["must_not_ask"]}


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def code_dirty() -> bool:
    """Uncommitted changes in code or schema (never asks git about data/holdout/)."""
    return bool(git("status", "--porcelain", "--", "eval", "prototype", "data/dev_v0.json",
                    "data/diary_schema_v0.json"))


def git_commit() -> str:
    """Short HEAD, plus '+dirty' when code or data differ from it."""
    return git("rev-parse", "--short", "HEAD") + ("+dirty" if code_dirty() else "")


def final_tags() -> list:
    return [t for t in git("tag", "--points-at", "HEAD").split() if t.startswith("final-")]


def release_problems(args, paths: dict) -> list:
    """Why a real --set test run must not start; [] when it may."""
    problems = []
    if args.runs != 1:
        problems.append(f"--runs must be 1 (got {args.runs})")
    if code_dirty():
        problems.append("uncommitted changes in eval/, prototype/ or the schema")
    if not final_tags():
        problems.append("HEAD has no final-* tag (freeze it: git tag final-v0)")
    if not args.score_only and paths["scoreboard"].exists():
        problems.append(f"{paths['scoreboard'].relative_to(ROOT)} exists: the test set runs once")
    return problems


def writable(path) -> bool:
    """True when path, or its nearest existing parent, can be written."""
    while not path.exists():
        path = path.parent
    return os.access(path, os.W_OK)


def dry_run(args, paths: dict) -> None:
    """Print PASS / FAIL per path and flag check, then exit (1 on any FAIL).
    From the data file only must_not_ask phrase keys are read (unmapped ones are printed,
    nothing else). For --set test the release state
    (tag, clean code, --runs 1, no scoreboard yet) is shown as TODO, enforced in the real run."""
    load_dotenv(ROOT / ".env")
    checks = [
        (f"data file exists: {paths['data'].relative_to(ROOT)}", paths["data"].is_file()),
        (f"schema exists: {SCHEMA.relative_to(ROOT)}", SCHEMA.is_file()),
        (f"prompt version: {args.version}", args.version in PROMPTS),
        ("runs >= 1", args.runs >= 1),
        ("GROQ_API_KEY is set", args.score_only or bool(os.environ.get("GROQ_API_KEY"))),
        (f"writable: {paths['runs_dir'].relative_to(ROOT)}/", writable(paths["runs_dir"])),
        (f"writable: {RESULTS.relative_to(ROOT)}/", writable(RESULTS)),
    ]
    unmapped = unmapped_phrases(must_not_ask_keys(paths["data"])) if paths["data"].is_file() else []
    checks.append(("every must_not_ask phrase maps in NOT_ASK"
                   + (f" (unmapped: {', '.join(map(repr, unmapped))})" if unmapped else ""),
                   paths["data"].is_file() and not unmapped))
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if args.set == "test":
        problems = release_problems(args, paths)
        for problem in problems:
            print(f"TODO  {problem}")
        if not problems:
            print("READY  release checks pass")
    failed = sum(not ok for _, ok in checks)
    print(f"dry run: {'FAIL' if failed else 'PASS'} ({len(checks) - failed}/{len(checks)} checks)")
    sys.exit(1 if failed else 0)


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
    for mode, d, given in (("off", diary, []), ("on", merged, answers)):
        guessed = find_guesses(s, d, answered_paths(s, diary, given))
        counts, invented, verdicts = score_values(s, d, guessed)
        counts += score_fabrication(d, s["transcript"], {a[2] for a in given}) + guess_counts(guessed)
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


def main(argv=None):
    args = parse_args(argv)
    paths = SETS[args.set]
    if args.dry_run:
        dry_run(args, paths)
    if args.set == "test" and (problems := release_problems(args, paths)):
        sys.exit("Final test run refused:\n- " + "\n- ".join(problems))
    scenarios = load_scenarios(paths["data"])
    folders = [paths["runs_dir"] / args.version / f"run{k}" for k in range(1, args.runs + 1)]
    if not args.score_only:
        patience = Patience()
        for folder in folders:
            extract_run(folder, scenarios, args.version, patience)
    check_saved(folders, scenarios, args.score_only)
    runs = [score_run(f, scenarios) for f in folders]
    RESULTS.mkdir(exist_ok=True)
    command = f".venv/bin/python eval/eval.py --runs {args.runs}"
    info = {"date": date.today().isoformat(), "version": args.version, "model": MODEL,
            "commit": git_commit(), "invalid": sum(r["invalid"] for r in runs),
            "command": command + (" --set test" if args.set == "test" else ""),
            "title": paths["title"], "data": paths["data"].relative_to(ROOT),
            "unscored": unscored_phrases(scenarios)}
    write_scoreboard(paths["scoreboard"], runs, [s["id"] for s in scenarios], info)
    write_spotcheck(paths["spotcheck"], runs)
    print(f"Wrote {paths['scoreboard'].relative_to(ROOT)} and {paths['spotcheck'].relative_to(ROOT)} "
          f"({len(runs)} runs, commit {info['commit']})")


if __name__ == "__main__":
    main()
