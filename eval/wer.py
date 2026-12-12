"""Word error rate (WER) of the Whisper transcripts of data/audio/a1-a5 against their references.

Usage: .venv/bin/python eval/wer.py      (no Groq: reads saved transcripts only)
References: data/audio_refs.json maps each clip to a dev scenario; the reference is that
scenario's transcript in data/dev_v0.json. Hypotheses: prototype/out/<clip>.json, written by
prototype/transcribe.py. Prints WER per file + overall and writes results/wer.md.

WER = (substitutions + deletions + insertions) / reference words, both sides normalized first.
Overall = all errors / all reference words (not the mean of the per-file WERs).
"""
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from match import ONES, TENS

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "data" / "audio_refs.json"
DEV = ROOT / "data" / "dev_v0.json"
HYP_DIR = ROOT / "prototype" / "out"
OUT = ROOT / "results" / "wer.md"

NORMALIZATION = [  # shown in results/wer.md; normalize() applies them in this order
    "lowercase",
    "'m3' / 'm³' -> 'cubic metres' ('12m3' counts as '12 m3')",
    "times: 'X o'clock' and 'X:00' -> 'X'; ':' or '.' between digits -> space ('7:30' -> '7 30')",
    "hyphens and slashes -> space; other punctuation removed (apostrophes inside words kept)",
    "number words -> digits: 0-19, tens, tens + unit ('twenty-two' -> '22', 'seven thirty' -> '7 30')",
    "ordinals -> digits ('tenth', '10th' -> '10'; 'twenty-first' -> '21')",
    "units: 'meter', 'meters', 'metre', 'm' -> 'metres' ('3m' counts as '3 m')",
    "fillers dropped: uh, um, er, ah, hmm",
    "'ok' -> 'okay'",
]
LIMITS = [
    "years spoken as words ('twenty twenty-six') stay '20 26', not '2026'",
    "decimals: '3.5' becomes '3 5' (time rule); 'three point five' becomes '3 point 5'",
    "'second' always becomes '2', also in 'metres per second' (same on both sides)",
    "spelling variants (centre / center) and name spellings count as errors",
]

ORDINAL_WORDS = ("_ first second third fourth fifth sixth seventh eighth ninth tenth eleventh "
                 "twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth "
                 "nineteenth").split()
ORDINALS = {w: i for i, w in enumerate(ORDINAL_WORDS) if i} | {"twentieth": 20, "thirtieth": 30}
CARDINALS = {w: i for i, w in enumerate(ONES)}
TEN_WORDS = {w: 10 * i for i, w in enumerate(TENS) if i > 1}
UNITS = {"meter": "metres", "meters": "metres", "metre": "metres", "m": "metres"}
FILLERS = {"uh", "um", "er", "ah", "hmm"}
SWAPS = {"ok": "okay"}


def clean_text(text: str) -> str:
    """Steps 1-4 of NORMALIZATION on the raw string."""
    t = text.lower().replace("\u2019", "'")
    t = re.sub(r"(\d)\s*m([3³])(?!\w)", r"\1 m\2", t)
    t = re.sub(r"\bm[3³](?!\w)", " cubic metres ", t)
    t = re.sub(r"\s*\bo'?\s?clock\b", "", t)
    t = re.sub(r"(\d+):00\b", r"\1", t)
    t = re.sub(r"(?<=\d)[:.](?=\d)", " ", t)
    t = re.sub(r"(\d)m\b", r"\1 m", t)
    t = re.sub(r"[-/–—]", " ", t)
    t = re.sub(r"(?<![a-z])'|'(?![a-z])", " ", t)
    return re.sub(r"[^\w\s']", " ", t)


def word_number(word: str):
    """'seven' -> 7, 'tenth' / '10th' -> 10, other words -> None."""
    m = re.fullmatch(r"(\d+)(?:st|nd|rd|th)", word)
    if m:
        return int(m.group(1))
    return CARDINALS.get(word, ORDINALS.get(word, TEN_WORDS.get(word)))


def numbers_to_digits(words: list) -> list:
    """Number words and ordinals -> digits; a tens word joins a following 1-9 ('twenty two' -> 22)."""
    out, i = [], 0
    while i < len(words):
        value = word_number(words[i])
        nxt = word_number(words[i + 1]) if i + 1 < len(words) else None
        if words[i] in TEN_WORDS and nxt is not None and 1 <= nxt <= 9 and not words[i + 1].isdigit():
            out.append(str(value + nxt))
            i += 2
            continue
        out.append(words[i] if value is None else str(value))
        i += 1
    return out


def normalize(text: str) -> list:
    """Text -> list of normalized words (see NORMALIZATION)."""
    words = numbers_to_digits(clean_text(text).split())
    words = [UNITS.get(w, SWAPS.get(w, w)) for w in words if w not in FILLERS]
    return words


def align(ref: list, hyp: list) -> list:
    """Minimum edit alignment: list of (op, ref_word, hyp_word), op in ok / sub / del / ins."""
    rows, cols = len(ref) + 1, len(hyp) + 1
    cost = [[0] * cols for _ in range(rows)]
    for i in range(rows):
        cost[i][0] = i
    for j in range(cols):
        cost[0][j] = j
    for i in range(1, rows):
        for j in range(1, cols):
            diff = ref[i - 1] != hyp[j - 1]
            cost[i][j] = min(cost[i - 1][j - 1] + diff, cost[i - 1][j] + 1, cost[i][j - 1] + 1)
    ops, i, j = [], len(ref), len(hyp)
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            ops.append(("ok" if ref[i - 1] == hyp[j - 1] else "sub", ref[i - 1], hyp[j - 1]))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            ops.append(("del", ref[i - 1], ""))
            i -= 1
        else:
            ops.append(("ins", "", hyp[j - 1]))
            j -= 1
    return ops[::-1]


def wer_counts(ref_text: str, hyp_text: str) -> dict:
    """Counts for one file: ref words, sub, del, ins, wer, and the aligned ops."""
    ref, hyp = normalize(ref_text), normalize(hyp_text)
    ops = align(ref, hyp)
    counts = Counter(op for op, _, _ in ops)
    errors = counts["sub"] + counts["del"] + counts["ins"]
    return {"ref_words": len(ref), "sub": counts["sub"], "del": counts["del"], "ins": counts["ins"],
            "wer": errors / len(ref) if ref else 0.0, "ops": ops}


def overall(results: list) -> dict:
    """Summed counts over files; WER = all errors / all reference words."""
    total = {k: sum(r[k] for r in results) for k in ("ref_words", "sub", "del", "ins")}
    errors = total["sub"] + total["del"] + total["ins"]
    total["wer"] = errors / total["ref_words"] if total["ref_words"] else 0.0
    return total


def load_pairs() -> list:
    """(clip, scenario id, reference text, hypothesis dict or None) per clip."""
    clips = json.loads(REFS.read_text())["clips"]
    dev = {s["id"]: s["transcript"] for s in json.loads(DEV.read_text())["scenarios"]}
    pairs = []
    for clip, sid in clips.items():
        path = HYP_DIR / f"{clip}.json"
        hyp = json.loads(path.read_text()) if path.exists() else None
        pairs.append((clip, sid, dev[sid], hyp))
    return pairs


def table(rows: list, total: dict) -> list:
    lines = ["| File | Reference | Ref words | Sub | Del | Ins | WER |", "|---|---|---|---|---|---|---|"]
    for clip, sid, r in rows:
        if r is None:
            lines.append(f"| {clip} | {sid} | | | | | no hypothesis: run prototype/transcribe.py |")
        else:
            lines.append(f"| {clip} | {sid} | {r['ref_words']} | {r['sub']} | {r['del']} | "
                         f"{r['ins']} | {100 * r['wer']:.1f}% |")
    lines.append(f"| **overall** | | {total['ref_words']} | {total['sub']} | {total['del']} | "
                 f"{total['ins']} | **{100 * total['wer']:.1f}%** |")
    return lines


def top_errors(results: list, n: int = 15) -> list:
    pairs = Counter((op, a, b) for r in results for op, a, b in r["ops"] if op != "ok")
    lines = ["| Count | Type | Reference | Whisper |", "|---|---|---|---|"]
    return lines + [f"| {c} | {op} | {a} | {b} |" for (op, a, b), c in pairs.most_common(n)]


def write_report(rows: list, total: dict, models: set) -> None:
    results = [r for _, _, r in rows if r]
    lines = ["# Whisper word error rate (a1-a5)", "",
             f"- Date: {date.today().isoformat()}",
             f"- Whisper model: {', '.join(sorted(models)) or 'unknown'} (Groq, no prompt / --vocab off)",
             "- References: dev transcripts via `data/audio_refs.json`",
             "- Command: `.venv/bin/python eval/wer.py`",
             "- Optimistic: author reading scripted text; real site audio will be worse.", "",
             "## WER", "", *table(rows, total), "",
             "## Normalization (both sides)", "", *[f"{i}. {s}" for i, s in enumerate(NORMALIZATION, 1)], "",
             "Known limits:", "", *[f"- {s}" for s in LIMITS], "",
             "## Most common errors", "", *top_errors(results), ""]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines))


def main():
    rows, models = [], set()
    for clip, sid, ref, hyp in load_pairs():
        rows.append((clip, sid, wer_counts(ref, hyp["text"]) if hyp else None))
        if hyp:
            models.add(hyp.get("model", "whisper-large-v3-turbo"))
    total = overall([r for _, _, r in rows if r])
    print("\n".join(table(rows, total)))
    write_report(rows, total, models)
    print(f"\nWrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
