"""R2 check: extract 5 dev diaries, find missing fields, ask at most 3 follow-up questions.

--check-only      reuse saved diaries in prototype/out/r2, no Groq calls
--show-map        only print the must_not_ask phrase -> paths map
--equipment-rule  evidence check also clears equipment copied from the task's `what`
--no-evidence     skip the evidence check (prototype/evidence.py)
"""
import json
import sys

from checker import has_content, parse_diary
from evidence import check_evidence
from extract import MODEL, ROOT, extract
from followup import build_questions, generic, get_value
from missing import find_missing

IDS = ["dev-002", "dev-006", "dev-007", "dev-008", "dev-009"]
OUT = ROOT / "prototype" / "out" / "r2"
NEEDED = 4  # pass = at least 4 of 5 scenarios

# must_not_ask phrase (text before "(") -> paths no question may target.
# Positions like [0] are ignored; a path also covers everything inside it.
NOT_ASK_MAP = {
    "personnel total": ["personnel.total"],
    "personnel breakdown": ["personnel.own_supervisors", "personnel.own_workers",
                            "personnel.subcontractors"],
    "delay cause": ["deviations_delays.cause"],
    "task durations": ["work_performed.duration_hours"],
    "safety": ["safety"],
    "weather": ["weather"],
}


def load_scenarios() -> dict:
    data = json.loads((ROOT / "data" / "dev_v0.json").read_text())
    return {s["id"]: s for s in data["scenarios"] if s["id"] in IDS}


def phrase(text: str) -> str:
    """'delay cause (stated)' -> 'delay cause'."""
    return text.split("(")[0].strip()


def print_map(scenarios: dict) -> None:
    used = {}
    for id_, s in scenarios.items():
        for text in s["must_not_ask"]:
            used.setdefault(phrase(text), []).append(id_)
    print("must_not_ask phrase -> paths no question may target")
    for p, ids in used.items():
        paths = ", ".join(NOT_ASK_MAP[p]) if p in NOT_ASK_MAP else "NOT MAPPED"
        print(f"  {p:<20} -> {paths:<70} ({', '.join(ids)})")
    print()


def is_forbidden(target: str, forbidden: list) -> bool:
    g = generic(target)
    return any(g == f or g.startswith(f + ".") for f in forbidden)


def warn_counts(id_: str, diary: dict, gold: dict) -> None:
    """Tasks are matched by position, so warn when list lengths differ from gold."""
    for field in ("work_performed", "deviations_delays"):
        got, want = len(diary.get(field) or []), len(gold.get(field) or [])
        if got != want:
            print(f"WARNING {id_}: {field} has {got} items, gold has {want}")


def find_causes(s: dict, diary: dict, missing: list, missed: list, bad: list) -> list:
    """Label each problem path: extraction miss, my rule, or question cap."""
    causes = []
    for p in missed:  # should have been asked, wasn't
        parent = p.rsplit(".", 1)[0]  # 'personnel.subcontractors[Sub-G Roofing]'
        if p in missing:
            causes.append(("question cap", p))  # rule found it, the 3-question cap dropped it
        elif "." in p and get_value(diary, parent) is None:
            causes.append(("extraction miss", p))  # the item itself was never extracted
        elif has_content(get_value(diary, p)):
            causes.append(("extraction miss", p))  # extraction filled a value that wasn't said
        else:
            causes.append(("my rule", p))
    for p in bad:  # was asked, shouldn't have been
        filled = has_content(get_value(diary, p))
        causes.append(("my rule" if filled else "extraction miss", p))
    return causes


def run_one(s: dict, diary: dict | None, evidence: str | None = None) -> dict:
    """evidence: None (off), "base" or "equipment" (base + equipment rule)."""
    if diary is None:
        return {"id": s["id"], "ok": False, "invalid": True}
    cleared = []
    if evidence:
        diary, cleared = check_evidence(diary, equipment_rule=evidence == "equipment")
    warn_counts(s["id"], diary, s["gold_diary"])
    missing = find_missing(diary)
    questions = build_questions(missing, diary)
    targets = {t for q in questions for t in q["targets"]}
    forbidden = [p for text in s["must_not_ask"] for p in NOT_ASK_MAP[phrase(text)]]
    missed = [p for p in s["missing_required"] if p not in targets]
    bad = sorted(t for t in targets if is_forbidden(t, forbidden))
    return {"id": s["id"], "questions": questions, "missed": missed, "bad": bad,
            "causes": find_causes(s, diary, missing, missed, bad), "cleared": cleared,
            "ok": not missed and not bad, "invalid": False}


def print_table(rows: list) -> None:
    print(f"\nModel: {MODEL}\n")
    print(f"{'scenario':<10}{'questions':<11}{'hit missing':<16}{'asked must_not':<16}cause")
    for r in rows:
        if r["invalid"]:
            print(f"{r['id']:<10}{'-':<11}{'invalid JSON':<16}{'-':<16}extraction miss")
            continue
        hit = "yes" if not r["missed"] else f"no ({len(r['missed'])} missed)"
        asked = "no" if not r["bad"] else f"yes ({len(r['bad'])})"
        cause = ", ".join(sorted({c for c, _ in r["causes"]})) or "-"
        print(f"{r['id']:<10}{len(r['questions']):<11}{hit:<16}{asked:<16}{cause}")
    for r in rows:
        if r["invalid"]:
            continue
        print(f"\n{r['id']}")
        for i, q in enumerate(r["questions"], 1):
            print(f"  Q{i}: {q['text']}\n      targets: {', '.join(q['targets'])}")
        for cause, path in r["causes"]:
            print(f"  {cause}: {path}")
        for path, value, reason in r["cleared"]:
            print(f"  evidence cleared ({reason}): {path} = {value!r}")
    passed = sum(r["ok"] for r in rows)
    print(f"\n{'PASS' if passed >= NEEDED else 'FAIL'}: {passed}/{len(rows)} (need {NEEDED})")


def evidence_mode() -> str | None:
    if "--no-evidence" in sys.argv:
        return None
    return "equipment" if "--equipment-rule" in sys.argv else "base"


def main():
    scenarios = load_scenarios()
    print_map(scenarios)
    if "--show-map" in sys.argv:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    diaries = {}
    for id_ in IDS:
        path = OUT / f"{id_}.json"
        if "--check-only" not in sys.argv:
            path.write_text(extract(scenarios[id_]["transcript"]))
        diaries[id_] = parse_diary(path.read_text())
    try:
        rows = [run_one(scenarios[id_], diaries[id_], evidence_mode()) for id_ in IDS]
    except NotImplementedError:
        print("find_missing() in prototype/missing.py is not written yet.")
        print("Diaries are saved; once it is, run again with --check-only.")
        return
    print_table(rows)


if __name__ == "__main__":
    main()
