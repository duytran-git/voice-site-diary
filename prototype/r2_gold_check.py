"""R2 rule check on gold: does find_missing + followup pass when extraction is perfect?

Gold diaries already contain the follow-up answers, so each missing_required field
is emptied first to rebuild the diary as it was before follow-up. No Groq calls.
"""
import copy

import run_r2
from followup import STEP, pick_item


def empty_field(diary: dict, path: str) -> None:
    """Empty the value at path in place (the reverse of a follow-up answer)."""
    if path == "safety":  # the whole block was unstated
        for key in ("incidents", "near_misses", "toolbox_talk"):
            diary["safety"][key] = ""
        return
    steps = STEP.findall(path)  # [(name, ""), ("", key), ...]
    node = diary
    for name, key in steps[:-1]:
        node = node[name] if name else pick_item(node, key)
    last = steps[-1][0]
    node[last] = "" if isinstance(node[last], str) else None


def main():
    rows = []
    for s in run_r2.load_scenarios().values():
        diary = copy.deepcopy(s["gold_diary"])  # copy, so the loaded gold stays unchanged
        for path in s["missing_required"]:
            empty_field(diary, path)
        rows.append(run_r2.run_one(s, diary))
    run_r2.print_table(rows)


if __name__ == "__main__":
    main()
