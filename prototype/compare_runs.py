"""Compare saved run 2 extractions with the current ones. No Groq calls, dev split only.

Usage: .venv/bin/python prototype/compare_runs.py
Before = prototype/out/run2/ (R1) and prototype/out/r2/run2/ (R2).
After  = prototype/out/ (R1) and prototype/out/r2/ (R2).
List items are matched to gold by shared words, not by position.
"""
import json

from checker import NOT_VALUES, check_quotes, parse_diary
from extract import ROOT
from run_r2 import IDS as R2_IDS, run_one

R1_IDS = ["dev-001", "dev-002", "dev-003"]
OUT = ROOT / "prototype" / "out"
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


def main():
    scenarios = load_scenarios()
    print_r2(scenarios)
    print_quotes(scenarios)
    print_known()
    print_rules(scenarios)


if __name__ == "__main__":
    main()
