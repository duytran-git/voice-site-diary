# voice-site-diary

Turns a spoken construction site diary into a structured daily diary, and asks follow-up
questions only about what the speaker didn't actually say.

**The agent pattern:** an LLM extracts the diary → deterministic code checks every value
against its verbatim quote and clears what the quote doesn't prove → the agent asks at most
3 questions about what's missing → answers are stored with their own quote.

*Portfolio prototype. Simulated data only. English only.*

**Results at a glance** (dev set: 10 simulated scenarios × 3 runs, gold written by the author)

- Completeness (gold's required values extracted correctly): 76.0% without follow-up questions → 89.5% with them
- Invented values (gold empty, filled): 1.0% of filled values; guessed personnel counts: dev 0.0%; test 1.3% without questions, 0.0% with
- Speech recognition WER: 4.4% (optimistic: author reading scripted text)
- Test set (20 unseen scenarios, 1 run): completeness held dev level, 85.9% without / 92.3% with
  questions (dev 76.0% / 89.5%); fabrication stayed near 0; question choice didn't generalise
  (needed questions 69% vs 91% on dev). See [Test set](#test-set-holdout)

## Why this matters

- **Evaluation discipline:** separate dev and test sets. Prompts were changed on dev only; the
  test set was locked, run once and scored only on frozen commits and never used for prompt changes. The gap
  on needed questions (91% dev vs 69% test) is reported as what it is: the question choice
  overfit to dev.
- **Spec-driven workflow:** code changes were specified as task tickets and implemented by an
  AI coding agent (Claude Code, rules in [CLAUDE.md](CLAUDE.md)); the author set the design and
  reviewed the results.

## Problem

A site manager's daily diary (weather, crews, work and hours, delays, safety, deliveries) is
typed at the end of a long day and comes out vague: "concrete work" says nothing about where,
who, how long or why it stopped, so it's worthless in a delay or cost dispute, exactly when it
matters. Speaking is fast, but a transcript often lacks a headcount, hours or safety status,
and a diary that guesses those is worse than one that leaves them blank.

## 30-second demo (dev-010, saved run-1 extraction, steps 2–3 rerun offline)

Screenshots of the demo page on dev-010:

1. An audio file (1:10) loaded and the paste box empty; after **Make diary** the Transcript box shows the dev-010 transcript, and Q1 asks about Sub-F Cooling.

   ![Demo page with the dev-010 transcript](docs/demo/1_input.png)

2. Three follow-up questions; Q1 asks how many workers came from Sub-F Cooling, answered "2", and the other boxes are left blank.

   ![Follow-up questions, Q1 about Sub-F Cooling answered 2](docs/demo/2_followup_sub_f.png)

3. The diary, each line with its source quote; the evidence check cleared Sub-F Cooling = 2 (vague quantity) and the total of 13, and the personnel line now shows Sub-F Cooling 2 with answer: "2". Temperature and the pressure test's equipment and hours are still missing.

   ![Diary lines with source quotes and the answer merged](docs/demo/3_diary_quotes.png)

Audio files are not included in the repo; all scenarios are provided as transcripts.

> "...two of us supervisors, three own workers, six from Sub-E Power, and **a couple of guys
> from Sub-F Cooling**. [...] Sub-F Cooling, the killed water guys, pressure tested the roof pipes."
> ("killed": ASR error for 'chilled', deliberate in the scenario)

1. **Extraction** (LLM) fills the Sub-F Cooling headcount with **2**, quoting that sentence.
2. **Evidence check** (code) clears it ("a couple" is not a number) and the total of 13 built on it.
3. **Questions** (templates), in priority order:
   - *How many workers from Sub-F Cooling were on site?*
   - *About 'pressure tested the roof pipes': what equipment or materials were used, and how many hours it took?*
   - *What was the weather today: the temperature?* A known miss: "Minus twenty" was said,
     but the extraction dropped it.
4. **Merge:** in the eval, a needed question gets the gold value (here 2), and the simulated
   answer ("Two.") is stored verbatim as `followup_quote`, so the eval measures question choice
   and merge, not answer parsing. Typed answers (terminal or demo page) must be digits. Each
   line shows its quote, or is marked **unconfirmed**.

## How it works

```
audio ──► [LLM] Whisper (whisper-large-v3-turbo) ──► transcript ◄── or pasted text
                                                        │
          [LLM] extraction (gpt-oss-120b, strict JSON schema, prompt v4)
                                                        │
          [code] evidence check: clear values their source_quote doesn't support
                                                        │
          [code] completeness check (required fields in data/diary_schema_v0.json)
                                                        │
          [code] ≤ 3 template questions, 1 round ──► answers stored as followup_quote
                                                        │
                                             diary JSON + Markdown
```

Two model calls per diary on Groq's free tier (Whisper only for audio; extraction about 5.4k
tokens). Everything after extraction is deterministic and unit-tested without API calls, one
file per step in `prototype/`.

**Evidence tracing.** Every value carries a verbatim `source_quote` from the transcript or a
`followup_quote` from an answer. `prototype/evidence.py` checks each filled *required* field
against its quote, whole words only, one rule per field type (never per scenario): numbers as
digits or spoken words; hours stated or derived from two clock times; dates with day, month and
year; text and `who` sharing a content word with the quote. "A couple", "a few", "several" never
count as a number, and "the supplier" is not a supplier name. A value that fails is cleared, so
the agent asks instead of keeping a guess; anything still empty after the questions is shown as
**unconfirmed**. Questions are fixed templates (safety → personnel → delays → work → weather).

**Key decisions** (full log with rejected alternatives: [docs/decisions.md](docs/decisions.md))

- Evidence check in code, not more prompt rules: prompt v3 → v4 still asked the right questions
  in only 2/5 scenarios. With the check, all the right questions and no forbidden ones in a
  median of 5 of the 7 dev scenarios that need questions (range 3–5).
- Template questions, not LLM-worded: deterministic, testable offline, no tokens, no new facts.

## Evaluation

**Data.** 10 dev scenarios (complete, missing information, noisy speech) with gold diaries,
expected follow-ups and must-not-ask lists, all simulated by the author. Prompts and rules were
tuned on dev only; a holdout set of 20 scenarios is kept apart and used once.
The holdout set (`data/holdout/test_v0.json`) was never used to tune prompts.

**Metrics** (per field, summed over 10 scenarios; mean and min–max over 3 runs)

- *Completeness:* share of gold's required values extracted correctly; free text needs ≥ 50% of gold's content words.
- *Fabricated:* quote not verbatim in the transcript or an answer, or a guess (a value gold
  only has from a follow-up answer, filled without one). *Invented:* gold empty, value filled.
- *With questions* uses simulated answers from gold: it measures which questions are asked and
  how answers merge, not how well real answers are understood.

**Dev results** ([results/dev_scoreboard.md](results/dev_scoreboard.md), prompt v4)

| Metric | Without questions | With questions |
|---|---|---|
| Completeness | **76.0%** (74.2–77.5) | **89.5%** (87.1–91.0) |
| Fabrication rate (all filled values) | 0.2% (0.0–0.4) | 0.2% (0.0–0.3) |
| Fabrication: personnel counts | 0.0% | 0.0% |
| Invented values | 1.0% (0.3–2.4) | 1.0% (0.3–2.2) |
| Field F1 | 81.2% (79.9–82.2) | 85.9% (84.5–86.8) |
| Needed questions (% of asked) | — | 90.7% (83.3–94.4) |
| Questions per diary | — | 1.80 |

> **What the eval caught.** A scorer fix (the guess rule) exposed 5.4% guessed personnel counts
> ("a couple of guys" read as 2 in all 3 runs of dev-010); the vague-quantity rule brought it to
> 0.0%. Then the computed total (13) built on that 2: now cleared too, and a kept one scores as a
> guess. Details: [docs/decisions.md](docs/decisions.md).

**Speech recognition** ([results/wer.md](results/wer.md)): WER **4.4%**, 749 words, 5 clips, scripted reading.

### Test set (holdout)

One run on the frozen commit `final-v1`: 20 unseen scenarios, same metrics as dev
([results/test_scoreboard.md](results/test_scoreboard.md)). Scoring crashed after generation on
must-not-ask phrases the dev-fitted scorer didn't know; the 8 phrases were mapped (stricter when
unsure) and the saved replies scored at `final-v1-score`, with no new Groq calls and no prompt or
rule changes ([docs/decisions.md](docs/decisions.md)).

**Extraction and the evidence check held up; question choice didn't generalise.**

| Metric | Test (20 scenarios × 1 run) | Dev (10 × 3 runs, mean) |
|---|---|---|
| Completeness, without / with questions | 85.9% / 92.3% | 76.0% / 89.5% |
| Fabrication, all values | 0.2% / 0.0% | 0.2% / 0.2% |
| Fabrication: personnel counts | 1.3% / 0.0% | 0.0% / 0.0% |
| Invented values | 1.3% / 1.3% | 1.0% / 1.0% |
| Field F1 | 83.0% / 85.6% | 81.2% / 85.9% |
| Needed questions (% of asked) | 69.2% | 90.7% |
| Questions per diary | 1.30 | 1.80 |
| Must-not-ask questions asked (per diary) | 0.15 (3 of 20) | 0.10 (1 per run of 10) |
| Cap drops (% of gold missing fields) | 0.0% | 1.1% |
| Right questions (all needed, none forbidden) | N/A | median 5/7 |

With follow-up on, the eval inserts the gold value for each needed question, so 92.3% assumes answers are parsed perfectly. Live typed answers must be digits.

- *Completeness held dev level.* A single run on n = 20 with no spread, so it is not read as an
  improvement. F1 and fabrication match dev; invalid JSON replies: 0 of 20.
- *Personnel guesses:* 1.3% without questions: the vague-quantity rule misses some test
  phrasings. The follow-up questions bring it to 0.0%.
- *Question choice:* only 69% of questions were needed (91% on dev) and 3 hit the must-not-ask
  list (one must-not-ask constraint, "more than one question", is a count rule and not scored).
  The question selection is fitted to dev.
- *Right questions:* N/A. That metric lives in the prototype's R2 check, which runs on dev only;
  the eval scorer has no equivalent yet (on the [roadmap](docs/roadmap.md)).
- Free-text spot-check: 19/20 auto-judged correct, not hand-checked
  ([results/test_free_text_spotcheck.md](results/test_free_text_spotcheck.md)).

## Limitations

- The evidence check covers required fields only; optional ones such as `work_phase` are never checked.
- Small, self-made eval: n = 10 dev scenarios, with gold diaries and answers written by the author.
- `who` copies guessed numbers: "Sub-F Cooling (2 men)" survives after the headcount is cleared.
- No Finnish: English speech and diaries only.
- No retry when the extraction's JSON fails to parse.
- No cloud deployment or monitoring yet (roadmap v2).

More in [docs/roadmap.md](docs/roadmap.md).

## How to run

Needs Python 3.14 and a free [Groq](https://console.groq.com) API key.

```bash
python3.14 -m venv .venv && .venv/bin/pip install -r requirements.txt
echo "GROQ_API_KEY=..." > .env
.venv/bin/python app.py                       # demo page, http://127.0.0.1:7860, local only
.venv/bin/python prototype/pipeline.py clip.mp3 --ask on   # command line, audio input
.venv/bin/python -m unittest discover -s prototype -p "test_*.py"   # tests, no API calls
.venv/bin/python eval/eval.py --runs 3        # dev scoreboard (Groq)
```

Demo page: paste a transcript (e.g. from `data/dev_v0.json`) or upload English audio (none in repo).

## Built with

Claude Code wrote the code. I owned the design, the simulated data, the gold answers, the
eval rules and the review of results.

## Repo layout

| Path | Contents |
|---|---|
| `app.py` | Local Gradio demo page (`test_app.py`: its tests) |
| `prototype/` | Pipeline steps and their unit tests |
| `eval/` | Dev scoreboard, WER, final test run (`run_final.py`) |
| `data/` | Diary schema, dev scenarios, audio-to-reference map (holdout kept apart) |
| `results/`, `docs/` | Scoreboards, WER, token budget; decision log, roadmap |
| `CLAUDE.md` | Rules for the coding agent (scope, holdout lock) |
