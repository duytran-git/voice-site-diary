"""Score R1 run 2 values: one verdict per gold field, using the rules in docs/decisions.md.

Usage: .venv/bin/python prototype/verdicts.py
Writes prototype/verdicts_run2.json and prints correct/missed/wrong/invented per scenario.
Copy the scores into prototype/values_ok.json by hand.
"""
import json
import sys

from side_by_side import rows, show, MISSING  # works because Python puts this script's folder on the import path

OUT = "prototype/verdicts_run2.json"
C, M, W, I = "correct", "missed", "wrong", "invented"

# Hand-made verdicts: path -> (verdict, rule, optional note). Rule numbers match docs/decisions.md;
# "Duy" = decided by Duy. Rows not listed are skipped (rules 1, 2) or must match gold exactly.
V = {
 "dev-001": {
  "work_performed[0].what": (C,3), "work_performed[0].who": (C,3),
  "work_performed[0].equipment_materials": (M,4,"hollow-core slabs missing"),
  "work_performed[0].location": (C,3),
  "work_performed[1].what": (C,3), "work_performed[1].who": (C,3),
  "work_performed[1].equipment_materials": (C,3),
  "work_performed[1].location": (M,4,"stair core missing"),
  "work_performed[1].work_phase": (W,7,"quote is real (stair core formwork) but supports cast-in-place, not interior partitions"),
  "safety.incidents": (C,3), "safety.near_misses": (M,6,"transcript says no near misses"),
  "deliveries[0].quantity": (C,3), "next_day_plan.value": (C,3), "attachments.value": (C,3),
 },
 "dev-002": {
  "date.value": (C,2,"year only in metadata"),
  "weather.conditions": (C,3), "weather.temperature_c": (C,2),
  "work_performed[0].what": (M,4,"winter protection (mats, tarps) missing"),
  "work_performed[0].who": (C,3),
  "work_performed[0].equipment_materials": (M,4,"concrete, heating mats, tarps missing"),
  "work_performed[0].duration_hours": (C,2),
  "work_performed[0].location": (M,4,"stair core missing"),
  "work_performed[0].phase_status": (I,5,"gold empty"),
  "work_performed[1].what": (C,3), "work_performed[1].who": (C,3),
  "work_performed[1].equipment_materials": (C,2,"steel + scissor lift only in follow-up answer"),
  "work_performed[1].duration_hours": (C,2), "work_performed[1].location": (C,3),
  "work_performed[1].phase_status": (I,5,"gold empty"),
  "deviations_delays[0].description": (W,7,"extraction put the cause here; quote is real"),
  "deviations_delays[0].cause": (C,3), "deviations_delays[0].affected_work": (C,3),
  "equipment_on_site[1]": (C,2), "next_day_plan.value": (C,3),
 },
 "dev-003": {
  "date.value": (C,2,"month and year only in metadata"),
  "work_performed[0].what": (C,3,"'about half done' is carried by phase_status"),
  "work_performed[0].who": (C,3),
  "work_performed[0].equipment_materials": (M,4,"wall elements missing"),
  "work_performed[0].location": (M,4,"grid A-C missing"),
  "work_performed[1].what": (C,3), "work_performed[1].who": (C,3),
  "work_performed[1].equipment_materials": (C,3),
  "work_performed[1].location": (M,4,"stair core missing"),
  "work_performed[1].work_phase": (M,6),
  "work_performed[1].phase_status": (C,"Duy","transcript says they moved on to edge protection"),
  "work_performed[2].what": (C,3), "work_performed[2].who": (C,3),
  "work_performed[2].equipment_materials": (I,5,"quote does not mention hand tools"),
  "work_performed[2].duration_hours": (C,2), "work_performed[2].location": (C,3),
  "work_performed[3].what": (C,3), "work_performed[3].who": (C,3),
  "work_performed[3].equipment_materials": (C,2), "work_performed[3].duration_hours": (C,2),
  "work_performed[3].location": (M,4,"shafts 1-2 missing"),
  "safety.incidents": (C,2), "safety.near_misses": (C,2), "safety.toolbox_talk": (C,2),
  "inspections[0].type": (M,6), "inspections[0].inspector": (M,6), "inspections[0].result": (M,6),
  "instructions_received[0].from": (C,3), "instructions_received[0].content": (C,3),
 },
}


def blank(v):
    return v is MISSING or v in ("", [], None)


def verdict_for(path, gold, ext, decided):
    """Return (verdict, rule, note) for one row."""
    if "followup_quote" in path or "from_metadata" in path:
        return ("skip", 2, "")
    if blank(gold) and blank(ext):
        return ("skip", 1, "")
    if path in decided:
        return (tuple(decided[path]) + ("",))[:3]  # pad a missing note with ""
    if gold == ext:
        return (C, "exact", "")
    sys.exit(f"UNDECIDED {path}: {gold!r} vs {ext!r}")  # every non-exact row needs a hand verdict


def score_scenario(gold_diary, ext, decided):
    counts = {C: 0, M: 0, W: 0, I: 0}
    lines = []
    for path, gold, e, _quote in rows(gold_diary, ext, "", MISSING):
        verdict, rule, note = verdict_for(path, gold, e, decided)
        if verdict != "skip":
            counts[verdict] += 1
        review = rule in (3, 5, 7, "Duy")  # rows a human must check
        lines.append(dict(path=path, gold=show(gold), ext=show(e), verdict=verdict,
                          rule=rule, note=note, review=review))
    # Catch typos: every hand verdict must match a real row.
    unused = set(decided) - {x["path"] for x in lines}
    assert not unused, unused
    return dict(score="/".join(str(n) for n in counts.values()), rows=lines)


def main():
    dev = {s["id"]: s for s in json.load(open("data/dev_v0.json"))["scenarios"]}
    out = {}
    for sid, decided in V.items():
        ext = json.load(open(f"prototype/out/{sid}.json"))
        out[sid] = score_scenario(dev[sid]["gold_diary"], ext, decided)
    json.dump(out, open(OUT, "w"), indent=1)
    for sid, r in out.items():
        print(sid, r["score"], "REVIEW rows:", sum(x["review"] for x in r["rows"]))


if __name__ == "__main__":
    main()
