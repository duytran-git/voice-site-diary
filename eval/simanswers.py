"""Simulated follow-up answers (rule D2, option A, decided by Duy 12.12.2026).

Each question target that maps to a gold missing field gets the gold value; its
followup_quote is the scenario's simulated_answer, copied verbatim. Any other target
(an unneeded question) gets no answer, so the field stays empty.
This measures question choice and merge, not answer parsing.
"""
import prototype_path  # noqa: F401
from answers import field_path
from followup import get_value
from match import blank
from walk import to_gold_path


def find_followup(scenario: dict, gold_path: str) -> dict | None:
    want = gold_path.lower()
    return next((f for f in scenario["expected_followups"]
                 if want in (t.lower() for t in f["targets"])), None)


def answer_for(scenario: dict, diary: dict, target: str) -> tuple | None:
    """(target, gold value, simulated answer text), or None when no answer is given."""
    gold = scenario["gold_diary"]
    gold_path = to_gold_path(target, diary, gold)
    followup = find_followup(scenario, gold_path) if gold_path else None
    if followup is None:
        return None
    value = get_value(gold, field_path(gold_path))
    return None if blank(value) else (target, value, followup["simulated_answer"])


def simulate(scenario: dict, diary: dict, questions: list) -> list[tuple]:
    """Answers in the format answers.merge_answers() takes."""
    found = (answer_for(scenario, diary, t) for q in questions for t in q["targets"])
    return [a for a in found if a]
