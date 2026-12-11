"""Decide which required diary fields are missing. Written by Duy."""


def find_missing(diary: dict) -> list[str]:
    """Return the paths of required fields that are empty in the extracted diary.

    Read the required fields and completeness rules in data/diary_schema_v0.json.
    Return only fields that are empty. Don't add fields that could be derived
    (e.g. personnel.total); followup.py attaches those to the right question.

    Path format (the same as missing_required in data/dev_v0.json):
        "safety"                                      a whole block
        "weather.temperature_c"                       a field inside a block
        "work_performed[1].equipment_materials"       a field of list item 1
        "deviations_delays[0].impact_hours"
        "personnel.subcontractors[Sub-G Roofing].workers"   a subcontractor, by name

    Example: find_missing(diary) -> ["weather.temperature_c", "work_performed[0].duration_hours"]
    """
    raise NotImplementedError("Duy writes this rule")
