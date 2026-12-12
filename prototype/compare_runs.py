"""Compare saved run 2 extractions with the current ones. No Groq calls, dev split only.

Usage: .venv/bin/python prototype/compare_runs.py
       .venv/bin/python prototype/compare_runs.py --versions v3 v4   (repeated runs per prompt version)
       .venv/bin/python prototype/compare_runs.py --evidence v4      (evidence check off / base / + equipment)
Before = prototype/out/run2/ (R1) and prototype/out/r2/run2/ (R2).
After  = prototype/out/ (R1) and prototype/out/r2/ (R2).
List items are matched to gold by shared words, not by position.
"""
import contextlib
import io
import json
import re
import statistics
import sys

from checker import NOT_VALUES, check_quotes, parse_diary
from evidence import check_evidence
from extract import ROOT
from followup import get_value
from run_r2 import IDS as R2_IDS, run_one

R1_IDS = ["dev-001", "dev-002", "dev-003"]
OUT = ROOT / "prototype" / "out"
VERSIONS = OUT / "versions"  # written by repeat_runs.py
FOLDERS = {"R1": (OUT / "run2", OUT), "R2": (OUT / "r2" / "run2", OUT / "r2")}
NAME_KEYS = ("what", "description", "material", "type", "content", "company_or_trade")


def load_scenarios() -> dict:
    data = json.loads((ROOT / "data" / "dev_v0.json").read_text())
    return {s["id"]: s for s in data["scenarios"]}


def load(folder, id_) -> dict | None:
    return parse_diary((folder / f"{id_}.json").read_text())


def blank(value) -> bool:
    """None, "" and [] are empty. 0 and False count as filled."""
    return value is None or value == "" or value == []


def words(item) -> set:
    """Words (3+ letters) from an item's name fields and quote, for matching."""
    if not isinstance(item, dict):
        return set()
    parts = [item.get(k) for k in NAME_KEYS] + [item.get("source_quote")]
    text = " ".join(p if isinstance(p, str) else " ".join(p or []) for p in parts)
    return {w for w in text.lower().replace(",", " ").split() if len(w) >= 3}


def match_items(gold: list, ext: list) -> tuple[dict, list]:
    """Pair each gold item with the unused extracted item sharing most words.
    Returns ({gold index: ext index}, [unmatched ext indexes])."""
    pairs, used = {}, set()
    for i, g in enumerate(gold):
        scores = [(len(words(g) & words(e)), j) for j, e in enumerate(ext) if j not in used]
        best = max(scores, default=(0, None))
        if best[0] > 0:
            pairs[i] = best[1]
            used.add(best[1])
    return pairs, [j for j in range(len(ext)) if j not in used]


def leaves(gold, ext, path="", skip=False):
    """Yield (path, gold value, extracted value, skip) for every value field.
    skip=True when the gold block has a followup_quote or from_metadata (rule 2)."""
    if isinstance(gold, dict) or isinstance(ext, dict):
        g, e = (gold if isinstance(gold, dict) else {}), (ext if isinstance(ext, dict) else {})
        skip = skip or bool(g.get("followup_quote")) or bool(g.get("from_metadata"))
        for key in dict.fromkeys(list(g) + list(e)):  # union of keys, order kept
            if key not in NOT_VALUES:
                yield from leaves(g.get(key), e.get(key), f"{path}.{key}".lstrip("."), skip)
    elif isinstance(gold, list) or isinstance(ext, list):
        yield from list_leaves(gold or [], ext or [], path, skip)
    else:
        yield path, gold, ext, skip


def list_leaves(gold: list, ext: list, path: str, skip: bool):
    if any(isinstance(x, dict) for x in gold + ext):  # list of items: match by words
        pairs, extra = match_items(gold, ext)
        for i, g in enumerate(gold):
            yield from leaves(g, ext[pairs[i]] if i in pairs else None, f"{path}[{i}]", skip)
        for j in extra:  # an item gold doesn't have: label it by its extracted position
            yield from leaves(None, ext[j], f"{path}[+{j}]", skip)
    else:  # list of strings, e.g. equipment_on_site: compare as sets
        g, e = {str(x).lower() for x in gold if x}, {str(x).lower() for x in ext if x}
        for x in sorted(g - e):
            yield f"{path}[{x}]", x, None, skip
        for x in sorted(e - g):
            yield f"{path}[{x}]", None, x, skip


def rule_rows(gold: dict, diary: dict) -> tuple[list, list]:
    """Return (rule 5 rows: gold empty, extraction filled; rule 6 rows: gold filled, extraction empty)."""
    invented, missed = [], []
    for path, g, e, skip in leaves(gold, diary):
        if blank(g) and not blank(e):
            invented.append(f"{path} = {e!r}")
        elif not blank(g) and blank(e) and not skip:
            missed.append(path)
    return invented, missed


def find_task(diary: dict, keyword: str) -> dict | None:
    for task in diary.get("work_performed") or []:
        text = f"{task.get('what', '')} {task.get('source_quote', '')}".lower()
        if keyword in text:
            return task
    return None


def known_status(diary: dict, check) -> str:
    result = check(diary)
    return "task not found" if result is None else ("STILL THERE" if result else "gone")


def field_filled(keyword, field, contains=None):
    """Build a check: is `field` of the task matching `keyword` filled (or containing text)?"""
    def check(diary):
        task = find_task(diary, keyword)
        if task is None:
            return None
        value = str(task.get(field) or "").lower()
        return contains in value if contains else value != ""
    return check


def sub_g_dropped(diary):
    names = [str(s.get("company_or_trade", "")) for s in diary["personnel"].get("subcontractors") or []]
    return not any("sub-g" in n.lower() for n in names)


KNOWN = [
    ("R1", "dev-002", "phase_status filled on stair core pour", field_filled("stair core", "phase_status")),
    ("R1", "dev-002", "phase_status filled on cable trays", field_filled("cable tray", "phase_status")),
    ("R1", "dev-003", "'hand tools' on edge protection", field_filled("edge protection", "equipment_materials", "hand tools")),
    ("R2", "dev-006", "Sub-G Roofing dropped from subcontractors", sub_g_dropped),
]


def print_r2(scenarios):
    print("== R2 hits (dev-002/006/007/008/009) ==")
    for label, folder in zip(("before", "after"), FOLDERS["R2"]):
        rows = [run_one(scenarios[i], load(folder, i)) for i in R2_IDS]
        hits = " ".join(f"{r['id']}:{'yes' if r['ok'] else 'no'}" for r in rows)
        print(f"  {label:<7}{sum(r['ok'] for r in rows)}/5   {hits}")


def print_quotes(scenarios):
    print("\n== Quotes OK (blocks with every quote found in transcript) ==")
    for run, ids in (("R1", R1_IDS), ("R2", R2_IDS)):
        for id_ in ids:
            cells = []
            for folder in FOLDERS[run]:
                good, total, _ = check_quotes(load(folder, id_), scenarios[id_]["transcript"])
                cells.append(f"{good}/{total}")
            print(f"  {run} {id_}   before {cells[0]:<7} after {cells[1]}")


def print_known():
    print("\n== Known problems ==")
    for run, id_, name, check in KNOWN:
        before, after = (known_status(load(f, id_), check) for f in FOLDERS[run])
        print(f"  {run} {id_} {name:<44} before {before:<15} after {after}")


def print_rules(scenarios):
    print("\n== R1 auto rule counts (5: gold empty, extraction filled; 6: gold filled, extraction empty) ==")
    for id_ in R1_IDS:
        gold = scenarios[id_]["gold_diary"]
        (inv_b, mis_b), (inv_a, mis_a) = (rule_rows(gold, load(f, id_)) for f in FOLDERS["R1"])
        print(f"  {id_}  rule 5: {len(inv_b)} -> {len(inv_a)}   rule 6: {len(mis_b)} -> {len(mis_a)}")
        for row in inv_a:
            if row not in inv_b:
                print(f"      new rule 5: {row}")
        for row in mis_a:
            if row not in mis_b:
                print(f"      new rule 6: {row}")


def run_stats(run_dir, scenarios) -> dict:
    """R2 hits, summed R1 rule 5/6 counts and 2 spot checks for one saved run."""
    with contextlib.redirect_stdout(io.StringIO()):  # hide run_one's length warnings
        hits = sum(run_one(scenarios[i], load(run_dir / "r2", i))["ok"] for i in R2_IDS)
    rule5 = rule6 = 0
    for id_ in R1_IDS:
        invented, missed = rule_rows(scenarios[id_]["gold_diary"], load(run_dir / "r1", id_) or {})
        rule5, rule6 = rule5 + len(invented), rule6 + len(missed)
    dev008 = load(run_dir / "r2", "dev-008") or {}
    dev003 = load(run_dir / "r1", "dev-003") or {}
    return {"hits": hits, "rule5": rule5, "rule6": rule6,
            "dev-008 delay": bool(dev008.get("deviations_delays")),
            "dev-003 total": (dev003.get("personnel") or {}).get("total") is not None}


RUNS_NEEDED = 3  # a version needs this many complete runs to be compared on median


def is_complete(run_dir) -> bool:
    """A run is complete when every R1 and R2 file was saved (invalid JSON still counts)."""
    return all((run_dir / "r1" / f"{i}.json").exists() for i in R1_IDS) and \
        all((run_dir / "r2" / f"{i}.json").exists() for i in R2_IDS)


def failed_calls(version) -> list:
    """Failed Groq calls logged by repeat_runs.py, marked if the file was saved later."""
    log = VERSIONS / version / "failures.jsonl"
    lines = log.read_text().splitlines() if log.exists() else []
    out = []
    for f in map(json.loads, lines):
        saved = (VERSIONS / version / f"run{f['run']}" / f["check"] / f"{f['id']}.json").exists()
        later = " (saved on a later try)" if saved else ""
        out.append(f"{f['time']} run{f['run']}/{f['check']}/{f['id']}: {f['error']} {f['status']}{later}")
    return out


def version_summary(version, scenarios) -> dict | None:
    """Print one version's results; return its medians, or None if incomplete."""
    runs = [r for r in sorted((VERSIONS / version).glob("run*")) if is_complete(r)]
    complete = len(runs) >= RUNS_NEEDED
    print(f"\n{version}: {len(runs)}/{RUNS_NEEDED} runs complete" + ("" if complete else "  INCOMPLETE, not compared"))
    for line in failed_calls(version):
        print(f"  failed call: {line}")
    if not runs:
        return None
    stats = [run_stats(r, scenarios) for r in runs]
    hits = [s["hits"] for s in stats]
    medians = {"hits": statistics.median(hits)}
    print(f"  R2 hits min/median/max: {min(hits)}/{medians['hits']}/{max(hits)}   per run {hits}")
    for key in ("rule5", "rule6"):
        values = [s[key] for s in stats]
        medians[key] = statistics.median(values)
        print(f"  {key} median: {medians[key]}   per run {values}")
    for key in ("dev-008 delay", "dev-003 total"):
        print(f"  {key} present: " + " ".join("yes" if s[key] else "no" for s in stats))
    return medians if complete else None


def print_versions(versions, scenarios):
    print("== Prompt versions (R2 hits of 5; rule 5/6 summed over dev-001/002/003) ==")
    results = {v: version_summary(v, scenarios) for v in versions}
    compared = {v: m for v, m in results.items() if m is not None}
    if len(compared) < 2:
        print("\nNo winner: fewer than 2 complete versions.")
        return
    # Highest median R2 hits wins; on a tie, the lower median rule 5 count wins.
    winner = max(compared, key=lambda v: (compared[v]["hits"], -compared[v]["rule5"]))
    print(f"\nWinner: {winner} (median R2 hits, tie broken by lower median rule 5)")


EVIDENCE_CONFIGS = {"off": None, "a) base": "base", "b) base + equipment": "equipment"}
LIST_PATH = re.compile(r"(work_performed|deviations_delays)\[(\d+)\]\.(\w+)")


def r2_scores(run_dir, scenarios, mode) -> tuple[int, int]:
    """(R2 hits, must_not_ask questions asked) for one saved run and evidence mode."""
    with contextlib.redirect_stdout(io.StringIO()):  # hide run_one's length warnings
        rows = [run_one(scenarios[i], load(run_dir / "r2", i), mode) for i in R2_IDS]
    return sum(r["ok"] for r in rows), sum(len(r.get("bad", [])) for r in rows)


def gold_path(gold: dict, diary: dict, path: str) -> str | None:
    """Translate an extracted list position to the matching gold item (None if no match)."""
    m = LIST_PATH.fullmatch(path)
    if not m:
        return path
    field, index, key = m.group(1), int(m.group(2)), m.group(3)
    pairs, _ = match_items(gold.get(field) or [], diary.get(field) or [])
    gold_index = next((g for g, e in pairs.items() if e == index), None)
    return None if gold_index is None else f"{field}[{gold_index}].{key}"


def judge(s: dict, diary: dict, path: str) -> str:
    """correct = gold has no transcript value there; WRONG = gold has one."""
    gp = gold_path(s["gold_diary"], diary, path)
    if gp is None:
        return "correct (no gold item)"
    if gp in s["missing_required"]:
        return f"correct (gold missing_required {gp})"
    value = get_value(s["gold_diary"], gp)
    value = value.get("value") if isinstance(value, dict) and "value" in value else value
    if isinstance(value, dict):  # 'safety': the block itself
        value = value.get("incidents")
    return f"correct (gold empty {gp})" if blank(value) else f"WRONG (gold {gp} = {value!r})"


def saved_diaries(run_dir) -> list:
    """(label, scenario id, diary) for the 8 saved dev diaries of one run."""
    out = [(f"r1/{i}", i, load(run_dir / "r1", i)) for i in R1_IDS]
    return out + [(f"r2/{i}", i, load(run_dir / "r2", i)) for i in R2_IDS]


def print_cleared(run_dir, scenarios, mode) -> tuple[int, int]:
    """Print cleared paths with a gold verdict; return (correct, wrong) counts."""
    good = bad = 0
    for label, id_, diary in saved_diaries(run_dir):
        if diary is None:
            print(f"    {label}: invalid JSON")
            continue
        for path, value, reason in check_evidence(diary, mode == "equipment")[1]:
            verdict = judge(scenarios[id_], diary, path)
            good, bad = good + verdict.startswith("correct"), bad + verdict.startswith("WRONG")
            print(f"    {label} {path} = {value!r} [{reason}] -> {verdict}")
    return good, bad


def gold_clears(scenarios, mode) -> list:
    """Values the check would clear in the gold diaries of all dev scenarios (should be none)."""
    return [(id_, path, value) for id_, s in scenarios.items()
            for path, value, _ in check_evidence(s["gold_diary"], mode == "equipment")[1]]


def print_evidence(version, scenarios):
    runs = sorted(r for r in (VERSIONS / version).glob("run*") if is_complete(r))
    print(f"== Evidence check on saved {version} outputs ({len(runs)} runs, no Groq) ==")
    for name, mode in EVIDENCE_CONFIGS.items():
        scores = [r2_scores(r, scenarios, mode) for r in runs]
        hits, asked = [h for h, _ in scores], [a for _, a in scores]
        print(f"\n{name}: R2 hits per run {hits}, median {statistics.median(hits)}; "
              f"must_not_ask asked per run {asked}, median {statistics.median(asked)}")
        if mode is None:
            continue
        wrong = []
        for r in runs:
            print(f"  {r.name} cleared:")
            good, bad = print_cleared(r, scenarios, mode)
            wrong.append(bad)
            print(f"  {r.name}: {good} correct-cleared, {bad} wrongly-cleared")
        gold = gold_clears(scenarios, mode)
        print(f"  wrongly-cleared per run {wrong}; gold clears on {len(scenarios)} dev diaries: {len(gold)}")
        for id_, path, value in gold:
            print(f"    gold {id_} {path} = {value!r}")


def main():
    scenarios = load_scenarios()
    if "--evidence" in sys.argv:
        print_evidence(sys.argv[sys.argv.index("--evidence") + 1], scenarios)
        return
    if "--versions" in sys.argv:
        print_versions(sys.argv[sys.argv.index("--versions") + 1:], scenarios)
        return
    print_r2(scenarios)
    print_quotes(scenarios)
    print_known()
    print_rules(scenarios)


if __name__ == "__main__":
    main()
