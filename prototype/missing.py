"""Decide which required diary fields are missing. Special cases decided by Duy."""
from checker import has_content

TOP_FIELDS = ["date", "site", "author"]  # each has a "value"
WEATHER_FIELDS = ["conditions", "temperature_c"]
TASK_FIELDS = ["what", "who", "equipment_materials", "duration_hours"]
DELAY_FIELDS = ["cause", "impact_hours"]


def is_empty(value) -> bool:
    """True for None, "" or only spaces. 0 is NOT empty (0 hours is a real answer)."""
    return value is None or (isinstance(value, str) and value.strip() == "")


def missing_top(diary: dict) -> list[str]:
    """Rule: date, site and author each need a value."""
    return [f for f in TOP_FIELDS if is_empty((diary.get(f) or {}).get("value"))]


def missing_weather(diary: dict) -> list[str]:
    """Rule: conditions and temperature are required; wind is optional."""
    weather = diary.get("weather") or {}
    return [f"weather.{f}" for f in WEATHER_FIELDS if is_empty(weather.get(f))]


def missing_safety(diary: dict) -> list[str]:
    """Rule: missing only if incidents is empty. A near miss or toolbox talk alone is not enough."""
    incidents = (diary.get("safety") or {}).get("incidents")
    return ["safety"] if is_empty(incidents) else []


def missing_personnel(diary: dict) -> list[str]:
    """Rule: a stated total is enough. Otherwise ask for each listed subcontractor
    without a count; own_supervisors/own_workers are never flagged."""
    people = diary.get("personnel") or {}
    if people.get("total") is not None and not people.get("total_is_computed"):
        return []  # total was stated
    subs = [s for s in people.get("subcontractors") or [] if not is_empty(s.get("company_or_trade"))]
    paths = [f"personnel.subcontractors[{s['company_or_trade']}].workers"
             for s in subs if s.get("workers") is None]
    counts = [people.get("own_supervisors"), people.get("own_workers")] + [s.get("workers") for s in subs]
    if all(c is None for c in counts):
        paths.append("personnel.total")  # no counts at all, so nothing to compute from
    return paths


def missing_in_list(diary: dict, field: str, required: list) -> list[str]:
    """Rule: each real task needs what/who/equipment/hours; each real delay needs
    cause and impact_hours. is_empty() lets 0 count as filled."""
    paths = []
    for i, item in enumerate(diary.get(field) or []):
        if not has_content(item):
            continue  # an empty placeholder item, not a real task or delay
        paths += [f"{field}[{i}].{k}" for k in required if is_empty(item.get(k))]
    return paths


def find_missing(diary: dict) -> list[str]:
    """Return the paths of required fields that are empty in the extracted diary.

    Path format (the same as missing_required in data/dev_v0.json):
        "safety", "weather.temperature_c", "work_performed[1].equipment_materials",
        "personnel.subcontractors[Sub-G Roofing].workers"
    Only empty fields are returned; followup.py attaches derivable ones.
    """
    return (missing_top(diary) + missing_weather(diary) + missing_safety(diary)
            + missing_personnel(diary)
            + missing_in_list(diary, "work_performed", TASK_FIELDS)
            + missing_in_list(diary, "deviations_delays", DELAY_FIELDS))
