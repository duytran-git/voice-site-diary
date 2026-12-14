"""Check an extracted diary: does it parse, and are its quotes real?"""
import json

NOT_COUNTED = {"equipment_on_site"}  # the schema gives it no quote
NOT_VALUES = {"source_quote", "followup_quote", "from_metadata", "status", "total_is_computed"}


def squash(text: str) -> str:
    """Lowercase, with every run of spaces/newlines turned into one space."""
    return " ".join(text.lower().split())


def quote_in_transcript(quote: str, transcript: str) -> bool:
    """True if quote appears word for word in transcript. Case and whitespace are
    ignored ('we had' matches 'We had'); punctuation and spelling still must match."""
    if quote.strip() == "":
        return False
    return squash(quote) in squash(transcript)


def parse_diary(text: str) -> dict | None:
    """Return the diary, or None if the text is not a JSON object."""
    try:
        diary = json.loads(text)
    except json.JSONDecodeError:
        return None
    return diary if isinstance(diary, dict) else None


def has_content(value) -> bool:
    """True if anything inside value is filled in. 0 and False count as filled."""
    if isinstance(value, dict):
        return any(has_content(v) for k, v in value.items() if k not in NOT_VALUES)
    if isinstance(value, list):
        return any(has_content(v) for v in value)
    return value is not None and value != ""


def get_quotes(block) -> list:
    """Return the block's quotes as a list, without empty ones."""
    quote = block.get("source_quote") if isinstance(block, dict) else None
    quotes = quote if isinstance(quote, list) else [quote]
    return [q for q in quotes if q]


def get_blocks(diary: dict) -> list:
    """List (name, block) for every block that has a value or a quote."""
    blocks = []
    for field, content in diary.items():
        if field in NOT_COUNTED:
            continue
        if isinstance(content, list):  # e.g. work_performed: each item is a block
            named = [(f"{field}[{i}]", item) for i, item in enumerate(content)]
        else:
            named = [(field, content)]
        blocks += [(name, b) for name, b in named if has_content(b) or get_quotes(b)]
    return blocks


def check_quotes(diary: dict, transcript: str) -> tuple[int, int, list]:
    """Return (blocks with correct quotes, all blocks, names of bad blocks)."""
    blocks = get_blocks(diary)
    bad = []
    for name, block in blocks:
        quotes = get_quotes(block)
        # No quotes at all is bad; with several quotes, every one must match.
        if not quotes or not all(quote_in_transcript(q, transcript) for q in quotes):
            bad.append(name)
    return len(blocks) - len(bad), len(blocks), bad
