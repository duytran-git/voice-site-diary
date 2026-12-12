"""Evidence check after extraction: a filled required field whose source_quote does
not support its value is cleared, so find_missing() asks about it.

One rule per field type, never per scenario. Matching is exact whole words
(lowercase, no stemming): "cancel" does not support "cancelled".
  number  digits or spoken words ("6", "six"; negatives also need "minus"/"below"/"-"),
          in any quote of the diary (a headcount may be said in a task sentence)
  hours   as number in the field's own quote, or "X and a half" forms, or the gap
          between two clock times in it ("from seven to three" = 8); 0 also passes
          when the quote states no stoppage ("didn't stop any work", "no delay")
  date    day, month and year each in the quote; parts in from_metadata are skipped
  text    at least one content word of the value is in the quote; a negated value
          ("none", "no incidents") needs a negation word in the quote
  who     like text, but a crew word only needs the same first 4 letters
          ("Plumbers" ~ "Sub-C Plumbing"); a quote with a pronoun or collective
          ("they", "our guys") cannot be checked, so the value is kept
Equipment rule (on by default, config b): equipment_materials whose content words are all in the
task's `what` is a copy of the task, not evidence, so it is cleared too.
Vague quantity: a subcontractor headcount is cleared when the part of the personnel quote
naming that company says "a couple", "a few", "several" or "some" and no number for it
("a couple of guys from Sub-F Cooling" is not 2); a stated total likewise, on the whole
quote. A number given in a follow-up answer is kept.
Generic supplier: deliveries supplier made only of generic nouns ("the supplier") is cleared.
Computed total: a total_is_computed total is cleared when any headcount it is built from was
cleared by a rule above (dev-010: 13 included the cleared "a couple" = 2).
"""
import copy
import re

from missing import is_empty

TOKEN = re.compile(r"\d+(?:[.:,]\d+)?|[a-z]+")
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORDINALS = ("_ first second third fourth fifth sixth seventh eighth ninth tenth eleventh "
            "twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth "
            "nineteenth twentieth").split()
MONTHS = ("_ january february march april may june july august september october "
          "november december").split()
STOP = set("the and with for from was were are had has have did this that them they "
           "their there about into onto all also some then but out off its his her who "
           "what which very just".split())
NEGATIONS = {"no", "none", "nobody", "nothing", "not", "zero", "without", "nil"}
NO_STOP_NEG = NEGATIONS | {"didn", "wasn", "weren", "never", "nobody"}
STOP_WORDS = {"stop", "stopped", "stopping", "stoppage", "delay", "delayed", "lost",
              "impact", "affected", "waited", "waiting", "standstill"}
CREW_REFS = {"they", "them", "their", "we", "us", "our", "guys", "men", "crew", "team",
             "lads", "people"}
CLOCK_CUES = {"from", "at", "to", "until", "till", "of", "since"}
MINUTES = {"fifteen": 0.25, "thirty": 0.5, "half": 0.5}


# ---------- words ----------

def tokens(text: str) -> list[str]:
    return TOKEN.findall(str(text).lower())


def has_phrase(phrase: str, words: list[str]) -> bool:
    """True if phrase (e.g. 'twenty one') is in words as whole words."""
    return f" {' '.join(tokens(phrase))} " in f" {' '.join(words)} "


def spoken(n: int) -> str:
    """0-99 as words: 21 -> 'twenty one'."""
    if n < 20:
        return ONES[n]
    return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])


def ordinal(n: int) -> str:
    """1-31 as an ordinal: 21 -> 'twenty first'."""
    if n <= 20:
        return ORDINALS[n]
    if n % 10 == 0:
        return "thirtieth"
    return f"{TENS[n // 10]} {ORDINALS[n % 10]}"


def content_words(text: str) -> set[str]:
    """Words of 3+ letters (or digits) that are not stopwords."""
    return {w for w in tokens(text) if (len(w) >= 3 or w.isdigit()) and w not in STOP}


# ---------- numbers and hours ----------

def number_forms(value: float, hours: bool = False) -> list[str]:
    """Ways a number can be said: 5.5 -> '5.5', 'five and a half', ..."""
    n, frac = int(abs(value)), abs(value) - int(abs(value))
    if frac == 0:
        forms = [str(n)] + ([spoken(n)] if n < 100 else [])
        return forms + (["an hour", "a full hour"] if hours and n == 1 else [])
    if frac == 0.5 and n < 100:
        forms = [f"{n}.5", f"{n},5", f"{spoken(n)} and a half", f"{spoken(n)} point five"]
        if hours and n == 0:
            forms += ["half an hour", "half hour"]
        if hours and n == 1:
            forms += ["an hour and a half"]
        return forms
    return [str(abs(value))]


def number_said(value: float, words: list[str], raw: str, hours: bool = False) -> bool:
    if not any(has_phrase(f, words) for f in number_forms(value, hours)):
        return False
    if value < 0:  # the minus must be said too
        return bool({"minus", "below"} & set(words)) or bool(re.search(r"-\s?\d", raw))
    return True


def parse_clock(words: list[str], i: int) -> float | None:
    """Clock time starting at words[i] ('10:30', 'ten thirty', 'seven'), or None."""
    w = words[i]
    if re.fullmatch(r"\d{1,2}:\d{2}", w):
        h, m = map(int, w.split(":"))
        return h % 12 + m / 60
    hour = int(w) if w.isdigit() else (ONES.index(w) if w in ONES else None)
    if hour is None or not 1 <= hour <= 24:
        return None
    after = words[i + 1:i + 3]
    if after[:1] and after[0] in ("hours", "hour", "men", "guys", "people", "workers"):
        return None  # 'seven hours' is a duration, not a clock time
    if after[:1] and after[0] in MINUTES:
        return hour % 12 + MINUTES[after[0]]
    if after == ["forty", "five"]:
        return hour % 12 + 0.75
    return hour % 12


def clock_times(words: list[str]) -> list[float]:
    """Clock times after a cue word: 'from seven', 'at ten thirty', 'instead of eight'."""
    times = []
    for i, w in enumerate(words[:-1]):
        if w not in CLOCK_CUES:
            continue
        j = i + 2 if words[i + 1] in ("about", "around") and i + 2 < len(words) else i + 1
        t = parse_clock(words, j)
        if t is not None:
            times.append(t)
    return times


def clock_gap_said(value: float, words: list[str]) -> bool:
    """True if two clock times in the quote are `value` hours apart (12-hour clock)."""
    times = clock_times(words)
    return any(abs((b - a) % 12 - value) < 0.01
               for a in times for b in times if a != b)


# ---------- dates and text ----------

def date_said(value: str, words: list[str], meta: list) -> bool:
    """Each part of dd.mm.yyyy not taken from metadata must be in the quote."""
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", str(value).strip())
    if not m:
        return False
    day, month, year = map(int, m.groups())
    parts = {
        "day": [str(day), ordinal(day)] if day <= 31 else [str(day)],
        "month": [MONTHS[month], str(month), f"{month:02d}"] if 1 <= month <= 12 else [],
        "year": [str(year), f"twenty {spoken(year % 100)}"],
    }
    return all(any(has_phrase(f, words) for f in forms)
               for part, forms in parts.items() if part not in (meta or []))


def text_said(value: str, words: list[str]) -> bool:
    if NEGATIONS & set(tokens(value)):  # 'none', 'no incidents': any negation supports it
        return bool(NEGATIONS & set(words))
    content = content_words(value) or set(tokens(value))
    return bool(content & set(words))


def no_stop_said(words: list[str]) -> bool:
    """'didn't stop any work', 'no delay', 'nothing was lost'."""
    return bool(NO_STOP_NEG & set(words)) and bool(STOP_WORDS & set(words))


def who_said(value: str, words: list[str]) -> bool:
    """A crew word matches on its first 4 letters; pronouns/collectives can't be checked."""
    if CREW_REFS & set(words):
        return True
    stems = {w[:4] for w in content_words(value) if not w.isdigit() and len(w) >= 4}
    return text_said(value, words) or bool(stems & {w[:4] for w in words if len(w) >= 4})


def supported(kind: str, value, quote: str, block: dict, all_quotes: str = "") -> bool:
    words = tokens(quote)
    if kind == "text":
        return text_said(value, words)
    if kind == "who":
        return who_said(value, words)
    if kind == "date":
        return date_said(value, words, block.get("from_metadata"))
    if not isinstance(value, (int, float)):
        return False
    if kind == "hours":
        return (number_said(value, words, quote, hours=True) or clock_gap_said(value, words)
                or (value == 0 and no_stop_said(words)))
    return number_said(value, tokens(all_quotes), all_quotes)


# ---------- which fields ----------

def quote_of(block: dict) -> str:
    """The block's source_quote(s) and followup_quote joined into one string."""
    parts = []
    for key in ("source_quote", "followup_quote"):
        q = block.get(key)
        parts += q if isinstance(q, list) else [q]
    return " | ".join(str(p) for p in parts if p)


def field_checks(diary: dict) -> list:
    """(path, container, key, kind, block with the quote) for each required field."""
    checks = [(f, diary[f], "value", "date" if f == "date" else "text", diary[f])
              for f in ("date", "site", "author") if isinstance(diary.get(f), dict)]
    weather = diary.get("weather") or {}
    checks += [("weather.conditions", weather, "conditions", "text", weather),
               ("weather.temperature_c", weather, "temperature_c", "number", weather)]
    checks += personnel_checks(diary.get("personnel") or {})
    for i, task in enumerate(diary.get("work_performed") or []):
        checks += [(f"work_performed[{i}].{k}", task, k, kind, task)
                   for k, kind in (("what", "text"), ("who", "who"),
                                   ("equipment_materials", "text"), ("duration_hours", "hours"))]
    for i, delay in enumerate(diary.get("deviations_delays") or []):
        checks += [(f"deviations_delays[{i}].{k}", delay, k, kind, delay)
                   for k, kind in (("description", "text"), ("cause", "text"),
                                   ("impact_hours", "hours"))]
    safety = diary.get("safety") or {}
    checks.append(("safety", safety, "incidents", "text", safety))
    return [c for c in checks if isinstance(c[1], dict)]


def personnel_checks(people: dict) -> list:
    """Stated total and subcontractor headcounts; a computed total is not checked."""
    checks = []
    if not people.get("total_is_computed"):
        checks.append(("personnel.total", people, "total", "number", people))
    for sub in people.get("subcontractors") or []:
        if isinstance(sub, dict) and not is_empty(sub.get("company_or_trade")):
            path = f"personnel.subcontractors[{sub['company_or_trade']}].workers"
            checks.append((path, sub, "workers", "number", people))
    return checks


# ---------- apply ----------

def clear(container: dict, key: str, kind: str) -> None:
    container[key] = "" if kind in ("text", "who", "date") else None


def copies_what(task: dict) -> bool:
    """Equipment rule: every content word of equipment_materials is already in `what`."""
    equip = content_words(task.get("equipment_materials") or "")
    return bool(equip) and equip <= content_words(task.get("what") or "")


def all_quotes(diary: dict) -> str:
    """Every quote in the diary, joined: evidence for numbers can be anywhere."""
    blocks = [v for v in diary.values() if isinstance(v, dict)]
    blocks += [i for v in diary.values() if isinstance(v, list) for i in v if isinstance(i, dict)]
    return " | ".join(q for q in map(quote_of, blocks) if q)


# ---------- vague quantities and generic suppliers ----------

VAGUE = ("a couple", "couple of", "a few", "several", "some")
GENERIC_SUPPLIER = {"supplier", "suppliers", "vendor", "company", "contractor", "subcontractor"}


def joined(block: dict, key: str) -> str:
    value = block.get(key) or ""
    return " | ".join(value) if isinstance(value, list) else str(value)


def is_vague(text: str) -> bool:
    words = tokens(text)
    return any(has_phrase(v, words) for v in VAGUE)


def company_parts(quote: str, company: str) -> list[str]:
    """Clauses of the quote (split at , ; . | and 'and') that name the company."""
    stems = {w[:4] for w in content_words(company) if len(w) >= 4 and not w.startswith("sub")}
    parts = re.split(r"[,;.|]|\band\b", quote.lower())
    return [p for p in parts if stems & {w[:4] for w in tokens(p) if len(w) >= 4}]


def vague_count(value, text: str) -> bool:
    """The text is vague about a number and does not say it."""
    return is_vague(text) and not number_said(value, tokens(text), text)


def clear_vague_counts(diary: dict) -> list:
    """Vague-quantity rule for subcontractor headcounts and a stated total."""
    people, cleared = diary.get("personnel") or {}, []
    quote, answer = joined(people, "source_quote"), joined(people, "followup_quote")
    for sub in people.get("subcontractors") or []:
        value = sub.get("workers") if isinstance(sub, dict) else None
        if not isinstance(value, (int, float)) or number_said(value, tokens(answer), answer):
            continue
        parts = company_parts(quote, str(sub.get("company_or_trade") or ""))
        if parts and any(is_vague(p) for p in parts) and not any(
                number_said(value, tokens(p), p) for p in parts):
            cleared.append((f"personnel.subcontractors[{sub['company_or_trade']}].workers",
                            value, "vague quantity"))
            sub["workers"] = None
    total = people.get("total")
    if (isinstance(total, (int, float)) and not people.get("total_is_computed")
            and not number_said(total, tokens(answer), answer) and vague_count(total, quote)):
        cleared.append(("personnel.total", total, "vague quantity"))
        people["total"] = None
    return cleared


def clear_generic_suppliers(diary: dict) -> list:
    cleared = []
    for i, item in enumerate(diary.get("deliveries") or []):
        words = content_words(item.get("supplier") or "") if isinstance(item, dict) else set()
        if words and words <= GENERIC_SUPPLIER:
            cleared.append((f"deliveries[{i}].supplier", item["supplier"], "generic supplier"))
            item["supplier"] = ""
    return cleared


HEADCOUNT_PATH = re.compile(r"personnel\.(own_supervisors|own_workers|subcontractors\[.+\]\.workers)")


def clear_computed_total(diary: dict, cleared: list) -> list:
    """A computed total is cleared when any headcount it is built from was cleared."""
    people = diary.get("personnel") or {}
    if not people.get("total_is_computed") or is_empty(people.get("total")):
        return []
    if not any(HEADCOUNT_PATH.fullmatch(path) for path, _, _ in cleared):
        return []
    total, people["total"] = people["total"], None
    return [("personnel.total", total, "computed from cleared count")]


def check_evidence(diary: dict, equipment_rule: bool = True) -> tuple[dict, list]:
    """Return (a copy of diary with unsupported values cleared, [(path, old value, reason)])."""
    diary = copy.deepcopy(diary)
    everywhere = all_quotes(diary)
    cleared = []
    for path, container, key, kind, block in field_checks(diary):
        value = container.get(key)
        if not is_empty(value) and not supported(kind, value, quote_of(block), block, everywhere):
            cleared.append((path, value, "not in quote"))
            clear(container, key, kind)
    if equipment_rule:
        for i, task in enumerate(diary.get("work_performed") or []):
            if isinstance(task, dict) and copies_what(task):
                cleared.append((f"work_performed[{i}].equipment_materials",
                                task["equipment_materials"], "copy of what"))
                task["equipment_materials"] = ""
    cleared += clear_vague_counts(diary) + clear_generic_suppliers(diary)
    cleared += clear_computed_total(diary, cleared)
    return diary, cleared
