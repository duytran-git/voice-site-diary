"""Walk gold and extracted diaries side by side, and map extracted paths to gold paths."""
import re

import prototype_path  # noqa: F401  (puts prototype/ on the import path)
from checker import quote_in_transcript
from compare_runs import match_items
from match import blank, text_ok

NOT_VALUES = {"source_quote", "followup_quote", "from_metadata", "status",
              "total_is_computed", "note"}
NO_QUOTE = {"equipment_on_site"}  # the schema gives it no quote, so no fabrication check
LIST_ITEM = re.compile(r"(work_performed|deviations_delays)\[(\d+)\](.*)")
HEADCOUNT = re.compile(r"personnel\.subcontractors\[(.+)\]\.workers")


def join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def leaves(gold, ext, path=""):
    """Yield (path, gold value, extracted value) for every value field.
    Items in lists are paired by shared words; an extra extracted item gets path [+j]."""
    if isinstance(gold, dict) or isinstance(ext, dict):
        g = gold if isinstance(gold, dict) else {}
        e = ext if isinstance(ext, dict) else {}
        for key in dict.fromkeys(list(g) + list(e)):
            if key not in NOT_VALUES:
                yield from leaves(g.get(key), e.get(key), join(path, key))
    elif isinstance(gold, list) or isinstance(ext, list):
        yield from list_leaves(gold or [], ext or [], path)
    else:
        yield path, gold, ext


def list_leaves(gold: list, ext: list, path: str):
    if any(isinstance(x, dict) for x in gold + ext):
        pairs, extra = match_items(gold, ext)
        for i, g in enumerate(gold):
            yield from leaves(g, ext[pairs[i]] if i in pairs else None, f"{path}[{i}]")
        for j in extra:
            yield from leaves(None, ext[j], f"{path}[+{j}]")
    else:
        yield from string_leaves(gold, ext, path)


def string_leaves(gold: list, ext: list, path: str):
    """Lists of strings (equipment_on_site): pair each gold item with a matching one."""
    left = [e for e in ext if not blank(e)]
    for i, g in enumerate(x for x in gold if not blank(x)):
        hit = next((e for e in left if text_ok(g, e)), None)
        if hit is not None:
            left.remove(hit)
        yield f"{path}[{i}]", g, hit
    for j, e in enumerate(left):
        yield f"{path}[+{j}]", None, e


def filled_values(value, path: str):
    """Yield (path, value) for every filled value inside one extracted block."""
    if isinstance(value, dict):
        for key, v in value.items():
            if key not in NOT_VALUES:
                yield from filled_values(v, join(path, key))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from filled_values(v, f"{path}[{i}]")
    elif not blank(value):
        yield path, value


def blocks(diary: dict):
    """(path, block) for each provenance block: top-level objects and list items."""
    for field, content in diary.items():
        if field in NO_QUOTE:
            continue
        if isinstance(content, list):
            yield from ((f"{field}[{i}]", item) for i, item in enumerate(content))
        else:
            yield field, content


def quote_list(block: dict, key: str) -> list:
    quote = block.get(key) if isinstance(block, dict) else None
    return [q for q in (quote if isinstance(quote, list) else [quote]) if q]


def block_supported(block, transcript: str, answers: set) -> bool:
    """Every source_quote is verbatim in the transcript and every followup_quote is a
    given answer; a block with no quote at all is not supported."""
    sources, followups = quote_list(block, "source_quote"), quote_list(block, "followup_quote")
    if not sources and not followups:
        return False
    return (all(quote_in_transcript(q, transcript) for q in sources)
            and all(f in answers for f in followups))


def paired_item(field: str, i: int, diary: dict, gold: dict) -> dict | None:
    """The extracted item that leaves() pairs with gold item i, or None."""
    items = diary.get(field) or []
    pairs, _ = match_items(gold.get(field) or [], items)
    return items[pairs[i]] if i in pairs else None


def gold_index(field: str, j: int, diary: dict, gold: dict) -> int | None:
    pairs, _ = match_items(gold.get(field) or [], diary.get(field) or [])
    return next((i for i, e in pairs.items() if e == j), None)


def gold_sub_name(name: str, diary: dict, gold: dict) -> str | None:
    ext = (diary.get("personnel") or {}).get("subcontractors") or []
    subs = (gold.get("personnel") or {}).get("subcontractors") or []
    j = next((k for k, s in enumerate(ext) if isinstance(s, dict)
              and str(s.get("company_or_trade", "")).lower() == name.lower()), None)
    pairs, _ = match_items(subs, ext)
    i = next((i for i, e in pairs.items() if e == j), None)
    return None if i is None else subs[i]["company_or_trade"]


def to_gold_path(path: str, diary: dict, gold: dict) -> str | None:
    """Rewrite an extracted path to gold's list positions / names; None if no gold item."""
    if m := LIST_ITEM.fullmatch(path):
        i = gold_index(m.group(1), int(m.group(2)), diary, gold)
        return None if i is None else f"{m.group(1)}[{i}]{m.group(3)}"
    if m := HEADCOUNT.fullmatch(path):
        name = gold_sub_name(m.group(1), diary, gold)
        return None if name is None else f"personnel.subcontractors[{name}].workers"
    return path
