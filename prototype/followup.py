"""Turn a list of missing field paths into at most 3 template follow-up questions."""
import re

MAX_QUESTIONS = 3
# Schema priority: safety, personnel total, delay cause/impact, task duration, weather.
PRIORITY = ["safety", "personnel", "deviations_delays", "work_performed", "weather"]

# Matches one step of a path: a plain name, or the text inside [...].
STEP = re.compile(r"([^.\[\]]+)|\[([^\]]+)\]")
HEADCOUNT = re.compile(r"personnel\.subcontractors\[(.+)\]\.workers")

# How each missing field is asked about inside a question.
ASK = {
    "what": "what was done",
    "who": "who did it and how many workers",
    "equipment_materials": "what equipment or materials were used",
    "duration_hours": "how many hours it took",
    "description": "what happened",
    "cause": "what caused it",
    "impact_hours": "how many hours of work were lost",
    "conditions": "the conditions",
    "temperature_c": "the temperature",
}


def get_value(diary: dict, path: str):
    """Return the value at path, or None if any step is missing."""
    value = diary
    for name, key in STEP.findall(path):  # one of name/key is "" each step
        if name:
            value = value.get(name) if isinstance(value, dict) else None
        elif isinstance(value, list):
            value = pick_item(value, key)
        else:
            value = None
    return value


def pick_item(items: list, key: str):
    """Pick a list item by position ("1") or by company name ("Sub-G Roofing")."""
    if key.isdigit():
        return items[int(key)] if int(key) < len(items) else None
    return next((it for it in items if isinstance(it, dict)
                 and str(it.get("company_or_trade", "")).lower() == key.lower()), None)


def generic(path: str) -> str:
    """Drop list positions/names: 'work_performed[1].who' -> 'work_performed.who'."""
    return re.sub(r"\[[^\]]*\]", "", path)


def group_key(path: str) -> str:
    """The block a path belongs to: 'weather', 'personnel', 'work_performed[1]'."""
    return re.match(r"[^.\[]+(\[\d+\])?", path).group(0)


def mentions(task: dict, company: str) -> bool:
    """Crude check that a task is about company: 'Sub-G Roofing' matches 'roofers'."""
    text = " ".join(str(task.get(k, "")) for k in ("who", "what", "source_quote")).lower()
    words = [w for w in company.lower().split() if len(w) >= 4 and not w.startswith("sub")]
    return any(w[:4] in text for w in words)  # first 4 letters, so 'roofing' ~ 'roofers'


def attach_derived(groups: dict, diary: dict, missing: list) -> None:
    """Add personnel.total and task 'who' fields to the headcount question they depend on."""
    tasks = diary.get("work_performed") or []
    personnel = diary.get("personnel") or {}
    for path in list(groups.get("personnel", [])):
        company = HEADCOUNT.fullmatch(path)
        if not company:
            continue
        extra = []
        if personnel.get("total") is None or personnel.get("total_is_computed"):
            extra.append("personnel.total")  # a computed total needs every headcount
        for i, task in enumerate(tasks):
            who_path = f"work_performed[{i}].who"
            no_count = not re.search(r"\d", str(task.get("who", "")))
            if who_path in missing or (mentions(task, company.group(1)) and no_count):
                extra.append(who_path)
        for p in extra:
            groups.setdefault(group_key(p), [])
            if p in groups[group_key(p)]:
                groups[group_key(p)].remove(p)  # move it out of the task's own question
            if p not in groups["personnel"]:
                groups["personnel"].append(p)


def sort_key(key: str) -> tuple:
    base = key.split("[")[0]
    rank = PRIORITY.index(base) if base in PRIORITY else len(PRIORITY)
    index = int(key.split("[")[1][:-1]) if "[" in key else 0
    return rank, index


def write_question(key: str, paths: list, diary: dict) -> str:
    """Template text for one question."""
    parts = list(dict.fromkeys(ASK.get(p.split(".")[-1], p.split(".")[-1]) for p in paths))
    if key == "safety":
        return "Were there any incidents or near misses today, and was there a toolbox talk?"
    if key == "weather":
        return f"What was the weather today: {' and '.join(parts)}?"
    if key == "personnel":
        names = [m.group(1) for p in paths if (m := HEADCOUNT.fullmatch(p))]
        if names:
            return f"How many workers from {' and '.join(names)} were on site?"
        return "How many people were on site in total?"
    if key.startswith(("work_performed", "deviations_delays")):
        item = get_value(diary, key) or {}
        name = item.get("what") or item.get("description") or key
        return f"About '{name}': {', and '.join(parts)}?"
    return f"What was the {key.replace('_', ' ')}?"


def build_questions(missing: list, diary: dict) -> list[dict]:
    """Return up to 3 questions as {'text': ..., 'targets': [paths]}."""
    groups = {}
    for path in missing:
        groups.setdefault(group_key(path), []).append(path)
    attach_derived(groups, diary, missing)
    keys = sorted((k for k in groups if groups[k]), key=sort_key)
    return [{"text": write_question(k, groups[k], diary), "targets": groups[k]}
            for k in keys[:MAX_QUESTIONS]]
