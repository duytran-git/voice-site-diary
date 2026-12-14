# Decisions

- Use strict json_schema: fixed invalid JSON in 1/3 dev scenarios.

## R1 values scoring rules (run 2)

Score per scenario is written as `correct/missed/wrong/invented` in
`prototype/values_ok.json`. One row = one gold leaf field (list items matched by
position). Per-row verdicts are in `prototype/verdicts_run2.json`.

1. Skip rows where gold and extraction are both empty.
2. Skip `followup_quote` and `from_metadata` rows. A gold value that exists, fully or
   partly, only thanks to a follow-up answer or recording metadata counts as correct when
   the extraction is empty or holds only the transcript part.
3. Same meaning, different words = correct.
4. Partial value (e.g. 1 of 2 items stated in the transcript) = missed.
5. Gold empty but extraction filled = invented. A value with no supporting source = invented.
6. Extraction empty while the transcript states the value = missed.
7. Gold has a value, extraction has a different value with a real supporting source = wrong
   (e.g. dev-001 work_phase "Interior partitions" for stair core formwork).

Rows decided by rules 3, 5 and 7 were checked by Duy. One override: dev-003
work_performed[1].phase_status "completed" = correct (transcript says they moved on).

Run 2 result: dev-001 31/3/1/0, dev-002 28/3/1/2, dev-003 42/8/0/1.

## Whisper vocab prompt (SITE_VOCAB)

`prototype/transcribe.py` passes a fixed list of site names and trade terms as
Whisper's `prompt` (`SITE_VOCAB`) when run with `--vocab`.
The list is fixed (no per-scenario terms) and was measured once, on a1 (Duy reading
dev-001), with whisper-large-v3-turbo:

| Error in dev-001 | Without vocab | With vocab |
|---|---|---|
| Koivurinne | Kuyvurin | Koiivurin |
| Sub-A Precast | Subaprakast | Sub-A Precast (fixed) |
| eight-hour day | A tower day | A tower day |
| metres | meters | meters |

Result: fixed 1 of 4 errors. Side effect: the prompt leaked into the text
("from the precast factory" became "from the Koivurinne, Sub-A Precast factory").
Punctuation held to the end with vocab, while without it the last 3 segments had none.
One run each, so treat this as a single measurement, not a stable result.

Vocab off by default: it inserted words not in the audio.

## Extraction prompt run 3: 2 new rules

Added to `PROMPT` in `prototype/extract.py`: (a) fill a value only if words in its
source_quote state it, never guess (phase_status and equipment_materials named);
(b) go through the transcript task by task, one item per task/delay/delivery/
subcontractor, don't drop or merge. Run 2 outputs kept in `prototype/out/run2/` and
`prototype/out/r2/run2/`. Compared with `prototype/compare_runs.py`, one run each, dev only.

| Check | Run 2 | Run 3 |
|---|---|---|
| R2 hits | 1/5 (dev-009) | 2/5 (dev-006, dev-009) |
| R1 quotes OK | 11/11, 9/9, 9/9 | 11/11, 10/10, 10/10 |
| R2 quotes OK | all OK | dev-006 8/9 (personnel filled, quote empty) |
| dev-002 phase_status on stair core pour | there | still there |
| dev-002 phase_status on cable trays | there | gone |
| dev-003 "hand tools" | there | gone |
| dev-006 Sub-G Roofing dropped | there | gone |
| R1 auto rule 5 (gold empty, ext filled) | 0 / 2 / 1 | 0 / 6 / 0 |
| R1 auto rule 6 (gold filled, ext empty) | 1 / 1 / 4 | 0 / 1 / 5 |

Auto counts match the hand scoring of run 2 except 2 known rows (dev-002 scissor lift
is follow-up only; dev-003 phase_status "completed" was a Duy override).

New problems from the rules:
- Rule (b) over-splits: dev-002 heating mats and tarps became its own task (gold has it
  inside the pour), which is all 4 new rule 5 rows in dev-002 and an extra R2 question.
- dev-008 dropped its only delay (concrete cancelled), so R2 misses cause + impact_hours.
- dev-003 personnel.total left empty although "fourteen" is said (rule (a) too strict?).

R2 still FAIL (2/5, need 4). Prompt kept as is for now; next change is Duy's call.

## Extraction prompt v3 vs v4 (3 runs each)

v4 = v3 plus two changes in `prototype/extract.py`: a spoken number is stated, not
inferred (fill it, quote must contain it); a task = one activity by one crew, with
supporting measures (winter protection, heating mats, tarps) inside that task.
Each version ran 3 times on dev (R1 dev-001/002/003 + R2 dev-002/006/007/008/009) with
`prototype/repeat_runs.py`; v3 run 1 reuses the run 3 outputs. No failed Groq calls.
Summary from `prototype/compare_runs.py --versions v3 v4`:

| | v3 | v4 |
|---|---|---|
| R2 hits min/median/max | 2/2/2 | 2/2/3 |
| Rule 5 median (per run) | 5 (6, 5, 0) | 2 (2, 7, 1) |
| Rule 6 median (per run) | 7 (6, 8, 7) | 5 (5, 5, 7) |
| dev-008 delay present | no, no, yes | no, yes, yes |
| dev-003 personnel.total present | no, yes, yes | yes, yes, yes |

Rule 5/6 are summed over dev-001/002/003 (auto counts, not hand-scored).

Decision: keep v4 (`PROMPT_VERSION = "v4"`). Median R2 hits tie at 2, so the lower
median rule 5 decides. Runs vary a lot (v4 rule 5 from 1 to 7), so 3 runs are a weak
signal. R2 still FAIL (median 2/5, need 4).

## Evidence check after extraction (`prototype/evidence.py`)

R2 was median 2/5 on v4. Fixed in code, not in the prompt (decided day 2). After
extraction, each filled required field is checked against its block's source_quote
and cleared if not supported, so `find_missing` asks about it. One rule per field
type, never per scenario:

- number (temperature, stated total, subcontractor workers): digits or spoken words,
  as whole words; a negative also needs "minus"/"below"/"-". A computed total is skipped.
- hours (duration, impact): as number, or "X and a half", or the gap between two clock
  times in the quote ("from seven to three" = 8).
- date: day, month and year each in the quote; parts in `from_metadata` are skipped.
- text (site, author, conditions, what, who, equipment, delay description/cause,
  safety incidents): at least one content word of the value in the quote; "none"-type
  values need a negation word.
- equipment rule (separate flag `--equipment-rule`): equipment_materials whose content
  words are all in the task's `what` is cleared (a copy of the task, not evidence).

Re-scored on the 3 saved v4 runs, no new Groq calls
(`prototype/compare_runs.py --evidence v4`):

| Config | R2 hits per run | Median | must_not_ask asked per run | Cleared: correct / wrong (runs 1, 2, 3) |
|---|---|---|---|---|
| off (before) | 2, 2, 3 | 2 | 0, 0, 0 | - |
| a) base rule | 2, 3, 4 | 3 | 0, 0, 0 | 1/2, 2/2, 1/3 |
| b) base + equipment | 3, 4, 5 | **4** | 0, 0, 0 | 6/2, 5/2, 5/3 |

Cleared paths are counted on the 8 saved dev diaries per run (R1 dev-001/002/003,
R2 dev-002/006/007/008/009) and judged against gold: correct = path in
`missing_required`, empty in gold, or an extra item gold doesn't have; wrong = gold
has a value there.

- dev-008 passes only because matching is exact-word, no stemming: "delivery
  cancelled" has no word in "...we had to cancel it". With stemming it would be
  kept and dev-008 would fail again.
- Wrongly cleared, every run: dev-003 `who` of the edge protection task
  ("carpenters (5)", quote says "they") and the riser pipe task ("Sub-C Plumbing (3)",
  quote says "Plumbers"). Run 3 also dev-008 Sub-A Precast workers = 4 (said in the
  task quote, not in the personnel quote). The values are right; the support is in
  another sentence or another word form. None reached an R2 question, but they would
  be asked in a real run and the value is lost until answered.
- Run on the 10 gold diaries, the rules clear 6 gold values: `who` in dev-003 (2),
  dev-004, dev-006, dev-007 (crew named elsewhere or as "our guys"), and dev-005
  `impact_hours` = 0 ("no work stopped"). dev-005 is not in R2, but its must_not_ask
  forbids asking delay impact, so the hours rule would break it if extraction gets 0.
- Remaining R2 fails with b): dev-002 temperature dropped by the 3-question cap
  (runs 1, 2; in roadmap, not fixed) and dev-008 delay not extracted at all (run 1).
- `run_r2.py` and `pipeline.py` apply the base rule by default; `--equipment-rule`
  adds b), `run_r2.py --no-evidence` turns it off. `compare_runs.py --versions` still
  scores without the check, so the v3/v4 table above stays reproducible.

Decision on which config to keep: Duy's.

### Update: config b) is the default; base rule fixed to clear nothing in gold

Decided by Duy: keep b) (base + equipment rule) as default (`--base-only` turns the
equipment rule off in `run_r2.py` and `pipeline.py`). Base rule changes, still per
field type:

- who: a quote with a pronoun or collective ("they", "our guys", "men", "crew")
  cannot be checked, so the value is kept. A crew word matches on its first 4
  letters ("Plumbers" ~ "Sub-C Plumbing", "roofers" ~ "Sub-G Roofing"). This prefix
  match is for `who` only; every other text field stays exact-word, so the dev-008
  cause still fails ("cancel" vs "cancelled") and is still asked.
- number (temperature, total, subcontractor workers): evidence may come from any
  quote in the diary (dev-008 "four men" sits in the task quote, not the personnel quote).
  Hours still need their own quote, so one task's hours can't support another's.
- impact_hours = 0: passes when the quote has a negation and a stoppage word
  ("it didn't stop any work", "no delay").

Re-scored on the 3 saved v4 runs (`compare_runs.py --evidence v4`, no Groq):

| Config b) | Run 1 | Run 2 | Run 3 | Median | Target |
|---|---|---|---|---|---|
| R2 hits | 3 | 4 | 5 | **4** | >= 4 |
| must_not_ask asked | 0 | 0 | 0 | 0 | 0 |
| Correct-cleared | 6 | 5 | 5 | | |
| Wrongly-cleared | 0 | 0 | 0 | 0 | 0 |
| Gold clears (10 dev gold diaries) | | | | 0 | 0 |

Base rule alone (a): hits 2, 3, 4 (median 3), 0 wrongly-cleared, 0 gold clears.
Remaining R2 fails: dev-002 temperature (3-question cap, run 1; roadmap) and dev-008
delay not extracted (run 1). Run 2's dev-002 now passes with b).
Trade-off: the who rule now keeps any value whose quote has "they"/"our"/"guys", so a
wrong crew in such a sentence is not caught.

## Scorer fixes found in preview, before run 3

Found in the 2-run preview (`results/preview_runs12.md`, not committed) on 12.12.2026,
before run 3, so no 3-run result was ever scored with the old scorer. Threshold (50% of
gold content words) unchanged. No Groq calls; runs 1-2 rescored with `--score-only`.

1. Quote matching ignores case and whitespace (`prototype/checker.py`,
   `quote_in_transcript`, shared by pipeline, R1/R2 checks and eval). Example: dev-003
   run 2 personnel quote "we had twelve guys on site, no wait, fourteen, ..." vs
   transcript "We had twelve guys ...": only the capital W differed, yet all 6 personnel
   values counted as fabricated. Words and punctuation must still match. The evidence
   check does not use this function: it still clears 0 values in the 10 dev gold diaries
   (base and base + equipment).
2. Ordinals become digits in the eval normalizer (`eval/match.py`): first..tenth and
   1st/2nd/3rd/4th... -> 1..10. Example: spot-check row 15, dev-008 location gold
   "Floor 4, grid 1-6" vs "fourth floor": before, "fourth" did not match "4" (recall
   0.2); now recall 0.4, still wrong, as Duy agreed (grid missing).
   Side effect: dev-003 run 2 location gold "Floor 4, grid A-C" vs "fourth floor" moved
   wrong -> correct (recall 2/3: the grid letters "A", "C" are under 3 letters, so they are
   not content words). By the row 15 logic this is a partial value. Not changed; noted for
   Duy.

Spot-check agreement with Duy (20 free-text verdicts, runs 1-2, ask off):
scorer v0 20/20 -> after fixes 20/20 (no sampled verdict changed).

Preview, runs 1-2 (mean), before -> after:

| Metric | ask off | ask on |
|---|---|---|
| Completeness | 76.1% -> 76.1% | 88.8% -> 88.8% |
| Fabrication rate | 1.2% -> 0.0% | 1.2% -> 0.0% |
| Fabrication: personnel counts | 6.8% -> 0.0% | 6.4% -> 0.0% |
| Fabrication: date, hours | 0.0% -> 0.0% | 0.0% -> 0.0% |
| Invented values | 1.7% -> 1.7% | 1.6% -> 1.6% |
| Field F1 | 80.9% -> 81.0% | 85.2% -> 85.3% |
| Question metrics | unchanged | unchanged |

## Template follow-up questions instead of LLM-worded

Follow-up questions come from fixed templates in `prototype/followup.py`, ranked
safety -> personnel -> delays -> work -> weather, max 3. Rejected: letting the LLM word
the questions. Why:

- deterministic: the same missing fields always give the same questions;
- testable offline: unit tests and the eval score questions without Groq calls;
- no tokens: questions cost nothing against the 200k tokens/day free tier;
- can't add facts: a template only names the missing field and the diary item it
  belongs to, so a question can't introduce a value that isn't in the diary.

LLM-worded questions stay on the roadmap (`docs/roadmap.md`).

## Scorer guess rule and two evidence rules (day 5)

**Scorer hole.** dev-010 says "a couple of guys from Sub-F Cooling". All 3 eval runs
extracted 2 workers (and a computed total of 13, and `who` = "Sub-F Cooling (2 men)" in
runs 1 and 3). The first scoreboard (7116d6e) scored this as correct and not fabricated:
gold has 2 from the follow-up answer, so it is never "gold empty", and fabrication was
judged per block, so the verbatim personnel quote made every number in it supported.

**Guess rule** (`eval/metrics.py`; Duy approved). A filled value at a gold
`missing_required` path that no given answer filled is a guess: never correct, counted as
fabricated. It covers numbers, and `who` values with a number their task quote does not
say; a `who` holding only what was said stays correct (rule 2 above). A computed total is
not a guess when none of its headcounts is. This changes the metric definitions, so
scoreboards before it are not comparable; the first one is kept as
`results/dev_scoreboard_7116d6e.md`.

**Evidence rules** (`prototype/evidence.py`; Duy approved):
- vague quantity: clear a subcontractor headcount when the part of the personnel quote
  naming that company says "a couple" / "a few" / "several" / "some" and no number for it;
  a stated total likewise; an answered number is kept;
- generic supplier: clear `deliveries.supplier` made only of generic nouns ("the supplier").
- Dropped: a toolbox-talk keyword rule (too dev-specific; roadmap).

Gold check (unit test `prototype/test_evidence.py`): neither rule clears anything in the
10 gold diaries, with or without the answers. Rescored on the same 30 saved replies with
`eval.py --score-only` (no Groq), ask off / ask on means:

| Config | Completeness | Fabrication (all) | Fabrication: personnel counts | Invented | F1 | Questions per diary |
|---|---|---|---|---|---|---|
| First scorer, old evidence (7116d6e) | 77.0% / 89.7% | 0.0% / 0.0% | 0.0% / 0.0% | 1.4% / 1.3% | 81.6% / 85.9% | 1.70 |
| Guess rule, old evidence | 76.0% / 88.8% | 1.0% / 0.9% | 5.4% / 5.1% | 1.4% / 1.3% | 80.8% / 85.1% | 1.70 |
| Guess rule + new rules (current) | 76.6% / 89.5% | 0.2% / 0.2% | 0.0% / 0.0% | 1.0% / 1.0% | 81.3% / 85.9% | 1.80 |

Story: the scorer fix exposed 5.4% personnel-count guesses; the vague-quantity rule
brought it to 0%. Right questions over the 7 dev scenarios that need questions stay
median 5/7: dev-010 still fails (guessed number copied into `who`, temperature dropped;
both on the roadmap).

## Computed total built on a cleared headcount (day 5 fix, before the test run)

**Gap.** After the vague-quantity rule cleared Sub-F Cooling's "a couple" = 2 in dev-010,
the computed `personnel.total` = 13 stayed in the diary (all 3 runs, ask off). The scorer
freed a computed total unless it found a subcontractor guess; the cleared count was blank,
so not a guess, and 13 matched gold by luck: scored correct, not fabricated. The "0.0%
personnel-count guesses" therefore did not cover a number built on the guess.

**Fix** (Duy approved; found after tagging `final-v0`, which stays as history):
- Evidence check (`prototype/evidence.py`): a computed total is cleared when any own or
  subcontractor headcount it is built from was cleared (reason "computed from cleared
  count"). The headcount question already targets `personnel.total`, so nothing new is asked.
- Scorer (`eval/metrics.py`): a computed total is a guess when any count behind it is
  guessed or blank (a listed subcontractor without a count, or an own count gold has).
  An own count blank in both gold and extraction does not count.

Gold check: no evidence rule clears anything in the 10 gold diaries, full or answers-emptied.
Rescored on the same 30 saved replies with `eval.py --score-only` (no Groq), ask off / ask on:

| Config | Completeness | Fabrication (all) | Fabrication: personnel counts | Invented | F1 | Questions per diary |
|---|---|---|---|---|---|---|
| Before (a80c2a1, `results/dev_scoreboard_a80c2a1.md`) | 76.6% / 89.5% | 0.2% / 0.2% | 0.0% / 0.0% | 1.0% / 1.0% | 81.3% / 85.9% | 1.80 |
| Total cleared + scorer rule (current) | 76.0% / 89.5% | 0.2% / 0.2% | 0.0% / 0.0% | 1.0% / 1.0% | 81.2% / 85.9% | 1.80 |

Only dev-010 ask off changes (completeness 79% → 74%): the total is now blank, so it is a
miss instead of a lucky hit. A read-only simulation before the fix (old evidence, total
counted as a guess) gave personnel 2.8% and completeness 76.0%; with the total cleared, the
personnel rate stays 0.0% and completeness lands on the same 76.0%. Ask on, questions and
the free-text spot-check are unchanged.

## Test scoring crashed after generation (day 5, final-v1)

Test scoring crashed after generation; NOT_ASK gained 8 phrases. The replies are from
`final-v1` (20 in `out/eval_test/v4/run1/`, not touched), scored at the commit tagged
`final-v1-score` with `eval.py --set test --runs 1 --score-only` (no Groq).

**Why.** 8 of the 14 distinct holdout must_not_ask phrases were unmapped: NOT_ASK was fitted to
dev phrasing, and `question_stats` crashed with `KeyError: 'wind speed'`. Only the phrase keys
(text before "(") were read to list them; no scenario content was printed.

**Mappings** (Duy approved; rule used: when unsure, map stricter; no new rules):

| Phrase | Paths no question may target |
|---|---|
| wind speed | `weather.wind_ms` |
| personnel | `personnel` |
| delay cause or impact | `deviations_delays.cause`, `deviations_delays.impact_hours` |
| slab pour duration | `work_performed.duration_hours` (every task, like "task durations") |
| name of the facility team person | `instructions_received.from`, `inspections.inspector`, `work_performed.who` (union, no guessing) |
| anything | all 15 top-level fields |
| anything except safety | all top-level fields except `safety` |
| more than one question | none: a count rule, not a path; the test scoreboard says "1 must_not_ask constraint ('more than one question') not scored" |

Mappings were frozen (committed and tagged) before any test score was computed.

**Guards added.** An unknown phrase now raises a `ValueError` naming the phrase instead of a
`KeyError`. `--dry-run` checks that every must_not_ask phrase of the set maps; for that it
now reads only the phrase keys of the holdout (it used to only stat the file), printing
nothing but unmapped keys.
