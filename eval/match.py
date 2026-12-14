"""When an extracted value counts as correct against gold (rule D1, decided by Duy 12.12.2026).

  number   same number (difference <= 0.01), no tolerance band
  date     each of day / month / year must match, except parts gold took from metadata
  enum     exact after lowercase + trim (work_phase, phase_status, form, on_time)
  none     safety fields: if either side means "none", both must mean "none"
  who      text rule, and every number in gold must also be in the extraction
  text     normalized (lowercase, no punctuation, number words and ordinals -> digits, words compared
           by first 4 letters): at least THRESHOLD of gold's content words are found
"""
import re

THRESHOLD = 0.5  # frozen 12.12.2026 by Duy: do not tune after seeing scores

NUMBER_KEYS = {"temperature_c", "wind_ms", "duration_hours", "impact_hours",
               "own_supervisors", "own_workers", "workers", "total"}
ENUM_KEYS = {"work_phase", "phase_status", "form", "on_time"}
NONE_KEYS = {"incidents", "near_misses", "toolbox_talk"}
DATE_PARTS = ("day", "month", "year")

WORD = re.compile(r"\d+(?:\.\d+)?(?:st|nd|rd|th)?|[a-z]+")
ORDINAL_DIGITS = re.compile(r"(\d+)(?:st|nd|rd|th)")  # '4th' -> '4'
ORDINALS = {w: str(i) for i, w in enumerate(
    "_ first second third fourth fifth sixth seventh eighth ninth tenth".split()) if i}
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
NUMBERS = {w: i for i, w in enumerate(ONES)} | {w: 10 * i for i, w in enumerate(TENS) if i > 1}
STOP = set("the and with for from was were are had has have did this that them they their "
           "there about into onto all also some then but out off its his her who what which "
           "very just our of on in at to by".split())
NEGATIONS = {"no", "none", "nobody", "nothing", "nil", "0", "not"}


def blank(value) -> bool:
    """None, "" (or spaces) and [] are empty. 0 and False count as filled."""
    return value is None or value == [] or (isinstance(value, str) and not value.strip())


def generic(path: str) -> str:
    """'work_performed[1].who' -> 'work_performed.who'."""
    return re.sub(r"\[[^\]]*\]", "", path)


def kind_of(path: str) -> str:
    """Which rule scores this field: number, date, enum, none, who or text."""
    g = generic(path)
    last = g.split(".")[-1]
    if g == "date.value":
        return "date"
    for kind, keys in (("number", NUMBER_KEYS), ("enum", ENUM_KEYS), ("none", NONE_KEYS)):
        if last in keys:
            return kind
    return "who" if last == "who" else "text"


def ordinal(word: str) -> str | None:
    """'fourth' or '4th' -> '4'; None for any other word."""
    m = ORDINAL_DIGITS.fullmatch(word)
    return m.group(1) if m else ORDINALS.get(word)


def tokens(text) -> list[str]:
    """Lowercase words and numbers; number words become digits ('twenty one' -> '21'),
    and so do ordinals ('fourth', '4th' -> '4')."""
    out, after_tens = [], False
    for word in WORD.findall(str(text).lower()):
        if digits := ordinal(word):
            out.append(digits)
            after_tens = False
            continue
        n = NUMBERS.get(word)
        if after_tens and n is not None and 0 < n < 10:
            out[-1] = str(int(out[-1]) + n)  # 'twenty' 'one' -> '21'
            after_tens = False
            continue
        out.append(str(n) if n is not None else word)
        after_tens = n is not None and n >= 20
    return out


def stems(text) -> set[str]:
    """Content words cut to 4 letters ('heavily' ~ 'heavy'); numbers kept whole."""
    return {t if t[0].isdigit() else t[:4] for t in tokens(text)
            if t[0].isdigit() or (len(t) >= 3 and t not in STOP)}


def recall(gold, ext) -> float:
    """Share of gold's content words found in the extraction."""
    want = stems(gold)
    if not want:
        return 1.0 if tokens(gold) == tokens(ext) else 0.0
    return len(want & stems(ext)) / len(want)


def text_ok(gold, ext) -> bool:
    return recall(gold, ext) >= THRESHOLD


def who_ok(gold, ext) -> bool:
    numbers = {t for t in tokens(gold) if t[0].isdigit()}
    return text_ok(gold, ext) and numbers <= set(tokens(ext))


def is_none(text) -> bool:
    words = tokens(text)
    return bool(words) and words[0] in NEGATIONS


def none_ok(gold, ext) -> bool:
    if is_none(gold) or is_none(ext):
        return is_none(gold) and is_none(ext)
    return text_ok(gold, ext)


def number_ok(gold, ext) -> bool:
    try:
        return abs(float(gold) - float(ext)) <= 0.01
    except (TypeError, ValueError):
        return False


def enum_ok(gold, ext) -> bool:
    if isinstance(gold, bool) or isinstance(ext, bool):
        return gold is ext
    return str(gold).strip().lower() == str(ext).strip().lower()


def date_parts(value) -> dict:
    """'10.12.2026' -> {'day': 10, 'month': 12, 'year': 2026}; '2026-12-10' works too."""
    parts = [int(p) for p in re.findall(r"\d+", str(value))]
    if parts and parts[0] > 31:  # year first
        parts = parts[::-1]
    return dict(zip(DATE_PARTS, parts))


def date_ok(gold, ext, from_metadata=()) -> bool:
    """Parts gold took from recording metadata are skipped: the eval has no metadata."""
    g, e = date_parts(gold), date_parts(ext)
    spoken = [p for p in DATE_PARTS if p not in (from_metadata or [])]
    return all(g.get(p) == e.get(p) for p in spoken)


def is_correct(path: str, gold, ext, from_metadata=()) -> bool:
    """Both values filled: does the extraction count as correct?"""
    kind = kind_of(path)
    if kind == "date":
        return date_ok(gold, ext, from_metadata)
    rule = {"number": number_ok, "enum": enum_ok, "none": none_ok, "who": who_ok}
    return rule.get(kind, text_ok)(gold, ext)
