"""Turn per-run counts into results/dev_scoreboard.md and the free-text spot-check file."""
import random
import statistics
from collections import Counter

from match import THRESHOLD

MODES = ("off", "on")
NOTE = "--ask on uses simulated gold answers; measures question choice and merge, not answer parsing."
# (label, numerator, denominator, percent?, ask on only?)
ROWS = [
    ("Completeness (required fields correct)", "req_ok", "req_gold", True, False),
    ("Fabrication rate (all filled values)", "fab_all", "vals_all", True, False),
    ("  fabrication: date", "fab_date", "vals_date", True, False),
    ("  fabrication: personnel counts", "fab_personnel", "vals_personnel", True, False),
    ("  fabrication: hours", "fab_hours", "vals_hours", True, False),
    ("Invented values (gold empty, filled)", "invented", "filled", True, False),
    ("Field F1", None, None, True, False),
    ("Needed questions (% of asked)", "needed", "questions", True, True),
    ("Questions per diary", "questions", "diaries", False, True),
    ("must_not_ask questions asked (count)", "must_not", None, False, True),
    ("Cap drops (% of gold missing fields)", "cap_dropped", "gold_missing", True, True),
]


def rate(c: Counter, num, den) -> float | None:
    if num is None:  # F1
        total = 2 * c["tp"] + c["fp"] + c["fn"]
        return 2 * c["tp"] / total if total else None
    if den is None:
        return float(c[num])
    return c[num] / c[den] if c[den] else None


def cell(values: list, pct: bool) -> str:
    values = [v for v in values if v is not None]
    if not values:
        return "n/a | n/a | n/a"
    show = (lambda v: f"{100 * v:.1f}%") if pct else (lambda v: f"{v:.2f}")
    return " | ".join(show(f(values)) for f in (statistics.mean, min, max))


def metric_table(runs: list) -> list[str]:
    lines = ["| Metric | off mean | off min | off max | on mean | on min | on max |",
             "|---|---|---|---|---|---|---|"]
    for label, num, den, pct, on_only in ROWS:
        cells = []
        for mode in MODES:
            if on_only and mode == "off":
                cells.append("— | — | —")
            else:
                cells.append(cell([rate(r["counts"][mode], num, den) for r in runs], pct))
        lines.append(f"| {label} | {' | '.join(cells)} |")
    return lines


def invented_table(runs: list) -> list[str]:
    totals = {m: sum((r["invented"][m] for r in runs), Counter()) for m in MODES}
    fields = sorted(set(totals["off"]) | set(totals["on"]),
                    key=lambda f: (-totals["off"][f] - totals["on"][f], f))
    lines = ["| Field | ask off | ask on |", "|---|---|---|"]
    lines += [f"| `{f}` | {totals['off'][f]} | {totals['on'][f]} |" for f in fields]
    return lines if fields else ["None."]


def scenario_table(runs: list, ids: list) -> list[str]:
    lines = ["| Scenario | ask off | ask on |", "|---|---|---|"]
    for id_ in ids:
        cells = []
        for mode in MODES:
            values = [rate(r["per_scenario"][id_][mode], "req_ok", "req_gold") for r in runs]
            values = [v for v in values if v is not None]
            cells.append(f"{100 * statistics.mean(values):.0f}%" if values else "n/a")
        lines.append(f"| {id_} | {' | '.join(cells)} |")
    return lines


def unscored_note(phrases: list) -> list[str]:
    """Footnote for must_not_ask constraints mapped to no path (count rules)."""
    if not phrases:
        return []
    names = ", ".join(f"'{p}'" for p in phrases)
    noun = "constraint" if len(phrases) == 1 else "constraints"
    return [f"{len(phrases)} must_not_ask {noun} ({names}) not scored", ""]


def write_scoreboard(path, runs: list, ids: list, info: dict) -> None:
    lines = [
        f"# {info.get('title', 'Dev scoreboard')}", "",
        f"> {NOTE}", "",
        f"- Date: {info['date']}",
        f"- Prompt version: {info['version']} (model `{info['model']}`, temperature 0)",
        f"- Commit: `{info['commit']}`",
        f"- Evidence check: base + equipment rule (pipeline default)",
        f"- Data: `{info.get('data', 'data/dev_v0.json')}`, {len(ids)} scenarios × {len(runs)} runs; "
        f"invalid JSON replies: {info['invalid']}",
        f"- Command: `{info['command']}`", "",
        f"Each metric is summed over all fields of the {len(ids)} scenarios per run; mean / min / max "
        "are over the runs. Both modes score the same extraction against the full gold diary "
        "(follow-up values included). Free-text match: normalized, ≥ "
        f"{THRESHOLD:.0%} of gold content words (threshold frozen 12.12.2026). "
        "Fabricated = filled value whose block has no quote found verbatim in the transcript "
        "or in a given answer (`equipment_on_site` has no quote and is not checked), or a guess: "
        "a value at a gold missing_required path that no answer filled (numbers, and `who` with "
        "an unsaid number); a guess is never correct. Guess rule added on day 5: not comparable "
        "with scoreboards before it (`results/dev_scoreboard_7116d6e.md`).", "",
        "## Metrics", "", *metric_table(runs), "", *unscored_note(info.get("unscored", [])),
        "## Invented values by field (sum over runs)", "", *invented_table(runs), "",
        "## Completeness per scenario (mean over runs)", "", *scenario_table(runs, ids), "",
    ]
    path.write_text("\n".join(lines))


def sample_verdicts(runs: list, size: int = 20) -> list:
    """About 2 free-text verdicts per scenario (ask off, all runs), fixed seed."""
    by_scenario = {}
    for r in runs:
        for v in r["verdicts"]:
            by_scenario.setdefault(v["id"], []).append(v)
    rng, picked = random.Random(0), []
    per = max(1, size // max(1, len(by_scenario)))
    for id_ in sorted(by_scenario):
        picked += rng.sample(by_scenario[id_], min(per, len(by_scenario[id_])))
    rest = [v for vs in by_scenario.values() for v in vs if v not in picked]
    picked += rng.sample(rest, max(0, min(size - len(picked), len(rest))))
    return sorted(picked, key=lambda v: (v["id"], v["run"], v["path"]))


def clean(value) -> str:
    return str(value).replace("|", "/").replace("\n", " ")


def write_spotcheck(path, runs: list) -> None:
    lines = ["# Free-text verdicts to hand-check", "",
             f"Sampled with a fixed seed from the ask-off verdicts of all runs. Rule: correct "
             f"when ≥ {THRESHOLD:.0%} of gold content words are found (frozen; not tuned).",
             "Fill the last column with ok / not ok.", "",
             "| # | Scenario | Run | Field | Gold | Extracted | Recall | Verdict | Duy |",
             "|---|---|---|---|---|---|---|---|---|"]
    for i, v in enumerate(sample_verdicts(runs), 1):
        verdict = "correct" if v["ok"] else "wrong"
        lines.append(f"| {i} | {v['id']} | {v['run']} | `{v['path']}` | {clean(v['gold'])} | "
                     f"{clean(v['ext'])} | {v['recall']} | {verdict} | |")
    path.write_text("\n".join(lines) + "\n")
