"""Diary dict -> Markdown, one line per block with its provenance (for the UI).

A line is confirmed when one of its source_quotes is found word for word in the transcript,
or when it holds a follow-up answer (followup_quote). Otherwise it is marked unconfirmed.
"""
from checker import NOT_COUNTED, NOT_VALUES, get_blocks, get_quotes, has_content, quote_in_transcript


def as_list(value) -> list:
    items = value if isinstance(value, list) else [value]
    return [v for v in items if v not in (None, "")]


def show(value) -> str:
    """One value as text: a list of dicts (e.g. subcontractors) becomes 'A 4, B 2'."""
    if isinstance(value, list):
        return ", ".join(show(v) for v in value if has_content(v))
    if isinstance(value, dict):
        return " ".join(str(v) for v in value.values() if v not in (None, ""))
    return str(value)


def values_text(block: dict) -> str:
    """'conditions: light snow, temperature_c: -8'; a {'value': x} block is just 'x'."""
    filled = {k: v for k, v in block.items() if k not in NOT_VALUES and has_content(v)}
    if list(filled) == ["value"]:
        return show(filled["value"])
    return ", ".join(f"{k}: {show(v)}" for k, v in filled.items())


def provenance(block: dict, transcript: str) -> str:
    """Quotes found in the transcript, answers given, or '**unconfirmed**'."""
    found = [q for q in get_quotes(block) if quote_in_transcript(q, transcript)]
    answers = as_list(block.get("followup_quote"))
    parts = [f'"{q}"' for q in found] + [f'answer: "{a}"' for a in answers]
    if block.get("from_metadata"):
        parts.append(f"from metadata: {', '.join(as_list(block['from_metadata']))}")
    return " · ".join(parts) if found or answers else "**unconfirmed**"


def diary_to_markdown(diary: dict, transcript: str) -> str:
    lines = []
    for name, block in get_blocks(diary):
        if isinstance(block, dict):
            lines.append(f"- **{name}**: {values_text(block)} — {provenance(block, transcript)}")
    for name in NOT_COUNTED:
        if has_content(diary.get(name)):
            lines.append(f"- **{name}**: {show(diary[name])} — **unconfirmed** (no quote in schema)")
    return "\n".join(lines) or "_Empty diary._"
