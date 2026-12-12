"""Ask the follow-up questions in the terminal and merge typed answers into the diary.

One input line per target field, so no answer has to be parsed out of free text.
Each answer is stored verbatim in its block's followup_quote (schema provenance).
A blank answer skips the field: it stays empty and unconfirmed.

The evidence check is NOT run on the merged diary (Duy's rule): it runs once, on the
extracted diary, before questions are asked. Only find_missing() runs again.
"""
import copy

from followup import build_questions, get_value, group_key
from missing import find_missing

NUMBERS = {"duration_hours", "impact_hours", "temperature_c", "workers", "total"}
TOP_FIELDS = {"date", "site", "author"}  # values live in {"value": ...}


def field_path(target: str) -> str:
    """The path that gets the value: 'safety' -> 'safety.incidents', 'site' -> 'site.value'."""
    if target == "safety":
        return "safety.incidents"
    if target in TOP_FIELDS:
        return f"{target}.value"
    return target


def to_number(text: str):
    """'6' -> 6, '6.5' -> 6.5, '-8' -> -8; None if not a number."""
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        return None
    return int(number) if number.is_integer() else number


def read_line(prompt: str, input_fn) -> str:
    try:
        return input_fn(prompt).strip()
    except EOFError:  # piped input ran out: treat as blank
        return ""


def ask_field(path: str, input_fn) -> tuple | None:
    """Ask for one field. Returns (value, typed text), or None when skipped."""
    is_number = path.rsplit(".", 1)[-1] in NUMBERS
    hint = "number, blank = skip" if is_number else "blank = skip"
    while True:
        text = read_line(f"  {path} ({hint}): ", input_fn)
        if not text:
            return None
        if not is_number:
            return text, text
        value = to_number(text)
        if value is not None:
            return value, text
        print("    please type a number, e.g. 6 or 6.5")


def ask_questions(questions: list, input_fn=input) -> list[tuple]:
    """Ask each question; return (target path, value, typed text) for every answered field."""
    answers = []
    for i, q in enumerate(questions, 1):
        print(f"\nQ{i}: {q['text']}")
        for target in q["targets"]:
            got = ask_field(field_path(target), input_fn)
            if got:
                answers.append((target, *got))
    return answers


def set_value(diary: dict, path: str, value) -> bool:
    """Set the value at path (same path format as get_value). False if its parent is missing."""
    parent_path, key = path.rsplit(".", 1)
    parent = get_value(diary, parent_path)
    if not isinstance(parent, dict):
        return False
    parent[key] = value
    return True


def add_followup_quote(block: dict, text: str) -> None:
    """One answer -> a string; several -> a list, like source_quote."""
    old = block.get("followup_quote")
    if not old:
        block["followup_quote"] = text
    else:
        block["followup_quote"] = (old if isinstance(old, list) else [old]) + [text]


def merge_answers(diary: dict, answers: list) -> tuple[dict, list]:
    """Return (merged copy, [(target, value, followup_quote)] for each field set)."""
    merged = copy.deepcopy(diary)
    done = []
    for target, value, text in answers:
        if not set_value(merged, field_path(target), value):
            print(f"  could not place answer for {target}: its item is not in the diary")
            continue
        if target == "personnel.total":
            merged["personnel"]["total_is_computed"] = False  # now stated, not computed
        add_followup_quote(get_value(merged, group_key(target)), text)
        done.append((target, value, text))
    return merged, done


def ask_and_merge(diary: dict, input_fn=input) -> dict:
    """Missing fields -> at most 3 questions -> answers merged -> find_missing() again."""
    questions = build_questions(find_missing(diary), diary)
    answers = ask_questions(questions, input_fn)
    merged, answered = merge_answers(diary, answers)
    return {"diary": merged, "questions": questions, "answered": answered,
            "still_missing": find_missing(merged)}
