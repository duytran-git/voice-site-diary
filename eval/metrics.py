"""Count what one diary scores against its gold diary. Rates are made in report.py.

Gold = the full gold diary in both modes (rule D3), so --ask off cannot reach fields
that only a follow-up answer gives.
"""
import re
from collections import Counter

import prototype_path  # noqa: F401
from match import blank, generic, is_correct, kind_of, recall
from run_r2 import NOT_ASK_MAP, phrase
from walk import block_supported, blocks, filled_values, leaves, to_gold_path

# Required fields, the same ones missing.py asks about.
REQUIRED = {"date.value", "site.value", "author.value", "weather.conditions",
            "weather.temperature_c", "personnel.total", "safety.incidents",
            "work_performed.what", "work_performed.who", "work_performed.equipment_materials",
            "work_performed.duration_hours", "deviations_delays.cause",
            "deviations_delays.impact_hours"}
# must_not_ask phrases run_r2 has no entry for (dev-004, dev-005).
NOT_ASK = NOT_ASK_MAP | {"toolbox talk": ["safety.toolbox_talk"],
                         "delay impact": ["deviations_delays.impact_hours"]}
FREE_TEXT = {"text", "who", "none"}
PERSONNEL_COUNT = re.compile(r"personnel\.(own_supervisors|own_workers|total|subcontractors\[\d+\]\.workers)")


def fabrication_group(path: str) -> str | None:
    """The groups Duy wants reported on their own (target 0%)."""
    if path == "date.value":
        return "date"
    if PERSONNEL_COUNT.fullmatch(path):
        return "personnel"
    if generic(path).split(".")[-1] in ("duration_hours", "impact_hours"):
        return "hours"
    return None


def score_leaf(counts: Counter, path: str, gold, ext, meta) -> bool | None:
    """Add one gold/extraction pair to counts. Returns the verdict when both are filled."""
    required = generic(path) in REQUIRED
    counts["req_gold"] += required and not blank(gold)
    if blank(gold):
        counts["fp"] += 1
        return None
    if blank(ext):
        counts["fn"] += 1
        return None
    ok = is_correct(path, gold, ext, meta)
    counts["tp" if ok else "fp"] += 1
    counts["fn"] += not ok
    counts["req_ok"] += required and ok
    return ok


def score_values(scenario: dict, diary: dict) -> tuple[Counter, Counter, list]:
    """(counts for completeness / F1 / invented, invented values by field, free-text verdicts)."""
    gold = scenario["gold_diary"]
    meta = (gold.get("date") or {}).get("from_metadata") or []
    counts, invented, verdicts = Counter(), Counter(), []
    for path, g, e in leaves(gold, diary):
        if blank(g) and blank(e):
            continue
        counts["filled"] += not blank(e)
        if blank(g):
            invented[generic(path)] += 1
            counts["invented"] += 1
        ok = score_leaf(counts, path, g, e, meta)
        if ok is not None and kind_of(path) in FREE_TEXT:
            verdicts.append({"path": path, "gold": g, "ext": e, "ok": ok,
                             "recall": round(recall(g, e), 2)})
    return counts, invented, verdicts


def score_fabrication(diary: dict, transcript: str, answers: set) -> Counter:
    """A filled value is fabricated when its block has no quote found in the transcript
    or in a given answer. Required and optional fields; equipment_on_site has no quote."""
    counts = Counter()
    for block_path, block in blocks(diary):
        supported = block_supported(block, transcript, answers)
        for path, _ in filled_values(block, block_path):
            for group in ("all", fabrication_group(path)):
                if group:
                    counts[f"vals_{group}"] += 1
                    counts[f"fab_{group}"] += not supported
    return counts


def is_forbidden(target: str, forbidden: list) -> bool:
    """Like run_r2.is_forbidden, and a parent target ('safety') also hits a child path
    ('safety.toolbox_talk'), because the safety question asks about the toolbox talk."""
    g = generic(target)
    return any(g == f or g.startswith(f + ".") or f.startswith(g + ".") for f in forbidden)


def question_stats(scenario: dict, diary: dict, questions: list, missing: list) -> Counter:
    """Needed questions, must_not_ask questions, and gold missing fields the cap dropped."""
    gold = scenario["gold_diary"]
    need = {p.lower() for p in scenario["missing_required"]}
    forbidden = [p for text in scenario["must_not_ask"] for p in NOT_ASK[phrase(text)]]
    to_gold = lambda p: (to_gold_path(p, diary, gold) or "").lower()  # noqa: E731
    asked, counts = set(), Counter(questions=len(questions), gold_missing=len(need))
    for q in questions:
        paths = {to_gold(t) for t in q["targets"]}
        asked |= paths
        bad = any(is_forbidden(t, forbidden) for t in q["targets"])
        counts["must_not"] += bad
        counts["needed"] += bool(paths & need) and not bad
    counts["cap_dropped"] = len(({to_gold(p) for p in missing} & need) - asked)
    return counts
