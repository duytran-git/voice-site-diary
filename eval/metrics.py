"""Count what one diary scores against its gold diary. Rates are made in report.py.

Gold = the full gold diary in both modes (rule D3), so --ask off cannot reach fields
that only a follow-up answer gives.

Guess rule (day 5, changes the metric definitions; scoreboards before it are not
comparable): a filled value at a gold missing_required path that no given answer filled
is a guess, because the transcript does not state it. A guess is never correct and counts
as fabricated. It covers numbers, and `who` values with a number their own task quote
does not say ("Sub-F Cooling (2 men)" from "a couple of guys"); a `who` holding only
what was said stays correct (decisions.md rule 2). A computed total is a guess when any
headcount it is computed from is a guess or blank (a listed subcontractor without a count,
or an own count gold has); otherwise it is not.
"""
import re
from collections import Counter

import prototype_path  # noqa: F401
from answers import field_path
from match import blank, generic, is_correct, kind_of, recall, tokens
from run_r2 import NOT_ASK_MAP, phrase
from walk import (HEADCOUNT, LIST_ITEM, block_supported, blocks, filled_values, leaves,
                  paired_item, quote_list, to_gold_path)

# Required fields, the same ones missing.py asks about.
REQUIRED = {"date.value", "site.value", "author.value", "weather.conditions",
            "weather.temperature_c", "personnel.total", "safety.incidents",
            "work_performed.what", "work_performed.who", "work_performed.equipment_materials",
            "work_performed.duration_hours", "deviations_delays.cause",
            "deviations_delays.impact_hours"}
TOP_FIELDS = ("date", "site", "author", "weather", "personnel", "work_performed",
              "deviations_delays", "safety", "inspections", "instructions_received",
              "deliveries", "equipment_on_site", "unusual_events", "next_day_plan", "attachments")
# Count rules, not fields: mapped to [] and listed under the scoreboard (Duy, day 5).
UNSCORED = {"more than one question"}
# must_not_ask phrases run_r2 has no entry for: dev-004, dev-005, then the holdout phrases
# found when test scoring crashed (Duy approved, day 5; when unsure, map stricter).
NOT_ASK = NOT_ASK_MAP | {
    "toolbox talk": ["safety.toolbox_talk"],
    "delay impact": ["deviations_delays.impact_hours"],
    "wind speed": ["weather.wind_ms"],
    "personnel": ["personnel"],
    "delay cause or impact": ["deviations_delays.cause", "deviations_delays.impact_hours"],
    "slab pour duration": ["work_performed.duration_hours"],
    "name of the facility team person": ["instructions_received.from", "inspections.inspector",
                                         "work_performed.who"],
    "anything": list(TOP_FIELDS),
    "anything except safety": [f for f in TOP_FIELDS if f != "safety"],
    "more than one question": [],
}


def not_ask_paths(text: str) -> list:
    """Paths a must_not_ask entry forbids; a phrase NOT_ASK lacks is an error, not a crash."""
    key = phrase(text)
    if key not in NOT_ASK:
        raise ValueError(f"must_not_ask phrase {key!r} has no entry in NOT_ASK (eval/metrics.py)")
    return NOT_ASK[key]


def unmapped_phrases(keys) -> list:
    return sorted(k for k in keys if k not in NOT_ASK)


def unscored_phrases(scenarios: list) -> list:
    return sorted({phrase(t) for s in scenarios for t in s["must_not_ask"]} & UNSCORED)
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


def leaf_path(path: str, gold: dict) -> str | None:
    """A gold path as leaves() writes it: subcontractor name -> position, 'safety' -> incidents."""
    if m := HEADCOUNT.fullmatch(path):
        subs = [str(s.get("company_or_trade", "")).lower()
                for s in (gold.get("personnel") or {}).get("subcontractors") or []]
        name = m.group(1).lower()
        return f"personnel.subcontractors[{subs.index(name)}].workers" if name in subs else None
    return field_path(path)


def answered_paths(scenario: dict, diary: dict, answers: list) -> set:
    """Leaf paths that a given follow-up answer filled."""
    gold = scenario["gold_diary"]
    paths = (to_gold_path(target, diary, gold) for target, _, _ in answers)
    return {leaf_path(p, gold) for p in paths if p} - {None}


def numbers(text) -> set:
    return {w for w in tokens(str(text)) if w.isdigit()}


def is_guess(path: str, value, diary: dict, gold: dict) -> bool:
    """Numbers are guesses; a `who` is one when it has a number its task quote doesn't say."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return True
    m = LIST_ITEM.fullmatch(path)
    if not (m and path.endswith(".who")):
        return False
    item = paired_item(m.group(1), int(m.group(2)), diary, gold) or {}
    return bool(numbers(value) - numbers(" ".join(quote_list(item, "source_quote"))))


OWN_COUNTS = ("own_supervisors", "own_workers")


def total_parts_known(found: set, diary: dict, gold: dict) -> bool:
    """No headcount behind a computed total is guessed or blank."""
    people, gold_people = diary.get("personnel") or {}, gold.get("personnel") or {}
    guessed = any(".subcontractors[" in p or p in {f"personnel.{k}" for k in OWN_COUNTS}
                  for p in found)
    own_blank = any(blank(people.get(k)) and not blank(gold_people.get(k)) for k in OWN_COUNTS)
    sub_blank = any(isinstance(sub, dict) and blank(sub.get("workers"))
                    for sub in people.get("subcontractors") or [])
    return not (guessed or own_blank or sub_blank)


def find_guesses(scenario: dict, diary: dict, answered: set) -> set:
    """Leaf paths holding a guess (see the module docstring)."""
    gold = scenario["gold_diary"]
    need = {leaf_path(p, gold) for p in scenario["missing_required"]} - answered
    found = {path for path, g, e in leaves(gold, diary)
             if path in need and not blank(g) and not blank(e) and is_guess(path, e, diary, gold)}
    if (diary.get("personnel") or {}).get("total_is_computed") and \
            total_parts_known(found, diary, gold):
        found.discard("personnel.total")
    return found


def guess_counts(guessed: set) -> Counter:
    """Guesses as fabricated values, overall and per reported group."""
    counts = Counter()
    for path in guessed:
        for group in ("all", fabrication_group(path)):
            if group:
                counts[f"fab_{group}"] += 1
    return counts


def score_values(scenario: dict, diary: dict, guessed: set = frozenset()) -> tuple[Counter, Counter, list]:
    """(counts for completeness / F1 / invented, invented values by field, free-text verdicts).
    A guessed path is scored wrong whatever its value."""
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
        if path in guessed:
            counts["req_gold"] += generic(path) in REQUIRED
            counts["fp"] += 1
            counts["fn"] += 1
            continue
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
    forbidden = [p for text in scenario["must_not_ask"] for p in not_ask_paths(text)]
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
