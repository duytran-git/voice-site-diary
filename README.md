# voice-site-diary

Turns a spoken construction site diary into a structured daily diary, and asks follow-up
questions when required information is missing.

*Portfolio prototype. Simulated data only.*

**Results at a glance** (dev set, 10 scenarios × 3 runs; test set: {{TODO}})

- Completeness (required fields correct): {{DEV_COMPLETENESS_OFF}} without follow-up questions → {{DEV_COMPLETENESS_ON}} with them
- Invented values (gold empty, extraction filled): {{DEV_INVENTED}}
- Speech recognition WER: 4.4% (optimistic: author reading scripted text)

## Problem

A site manager has to keep a daily diary covering weather, crews and headcounts, work done
and for how long, delays, safety and deliveries. Typed at the end of a long day, entries
come out short and vague. "Concrete work" says nothing about where, who, how many hours,
or why it stopped, so it's worthless in a dispute over delays or extra costs, which is
exactly when the diary matters. Speaking the diary is fast, but a transcript isn't a diary:
it's unstructured, and it often lacks a headcount, the hours, or the safety status. This
project turns 1–5 minutes of speech into a diary that follows a fixed schema. Every value
carries the exact quote it came from, and the agent asks at most 3 questions about what's
missing. It is designed not to guess; invented values are measured ({{DEV_INVENTED}}).

## Demo

```bash
pip install -r requirements.txt
echo "GROQ_API_KEY=..." > .env      # free Groq API key
python app.py                        # http://127.0.0.1:7860, local only
```

1. Upload an English audio file, or paste a transcript.
2. Answer up to 3 follow-up questions (a blank answer skips the field).
3. See the diary: each line with its source quote, or marked **unconfirmed**, plus the JSON.

{{SCREENSHOT}}

Each diary uses 1 Whisper call (audio only) and 1 extraction call (about 5.4k tokens).
Command-line version: `python prototype/pipeline.py data/audio/a1.mp3 --ask on`.

## How it works

```
audio ──► Whisper (Groq, whisper-large-v3-turbo) ──► transcript ◄── or pasted text
                                                        │
                    LLM extraction (gpt-oss-120b, strict JSON schema, prompt v4)
                                                        │
                    evidence check: clear values their source_quote doesn't support
                                                        │
                    completeness check (required fields in data/diary_schema_v0.json)
                                                        │
                    ≤ 3 follow-up questions, 1 round ──► answers stored as followup_quote
                                                        │
                                             diary JSON + Markdown
```

- Every value has a word-for-word `source_quote` from the transcript, or a
  `followup_quote` from an answer, or it is shown as unconfirmed.
- Questions come from fixed templates, ranked safety → personnel → delays → work → weather.
- The evidence check runs once, before the questions; answers are not re-checked.
- One file per step in `prototype/`: `transcribe.py`, `extract.py`, `evidence.py`,
  `missing.py`, `followup.py`, `answers.py`, `render.py`.

## Key decisions

- **Template questions, not LLM-worded ones.** Rejected: having the LLM write the
  questions. Why: templates are deterministic, can be tested without API calls, cost no
  tokens, and can't add facts that aren't in the diary. LLM wording is on the roadmap.
- **Evidence check in code, before the questions.** Rejected: more extraction prompt rules
  (prompt v3 → v4 still asked the right questions in only 2/5 scenarios). Why: a value whose
  quote doesn't support it is cleared, so the agent asks about it instead of keeping a
  guess. Result: all the right questions, and none of the forbidden ones, in a median of
  5 of the 7 dev scenarios that need questions (range 3–5 over 3 runs; small sample;
  `results/dev_scoreboard.md`).
- **Holdout used exactly once, on a tagged commit.** Rejected: checking the test set while
  tuning. Why: prompts and rules were tuned on the 10 dev scenarios only, so a single run
  on unseen scenarios from a frozen `final-v0` commit is the honest number.

## Evaluation

**Data.** 10 simulated dev scenarios with hand-written gold diaries (complete, missing
information, noisy speech), and a holdout set of 20 scenarios, used once at the end.

**Dev scoreboard** ([results/dev_scoreboard.md](results/dev_scoreboard.md), 3 runs: mean, min–max)

| Metric | Without questions | With questions |
|---|---|---|
| Completeness (required fields correct) | {{DEV_COMPLETENESS_OFF}} | {{DEV_COMPLETENESS_ON}} |
| Fabrication rate (filled values without a found quote) | {{DEV_FABRICATION_OFF}} | {{DEV_FABRICATION_ON}} |
| Invented values (gold empty, filled) | {{DEV_INVENTED_OFF}} | {{DEV_INVENTED_ON}} |
| Field F1 | {{DEV_F1_OFF}} | {{DEV_F1_ON}} |
| Needed questions (% of asked) | — | {{DEV_Q_NEEDED}} |
| Questions per diary | — | {{DEV_Q_PER_DIARY}} |

"With questions" uses simulated answers taken from the gold diary. It measures which
questions are asked and how answers are merged, not how well real answers are understood.

**Speech recognition** ([results/wer.md](results/wer.md)). Word error rate is **4.4%** over
749 reference words (5 clips, 1.0%–7.8%). **Optimistic: author reading scripted text; real
site audio will be worse.** Most errors are site and company names (Koivurinne →
"Kuyvurin", Sub-A Precast → "Subaprakast").

**Test set (holdout).** {{TODO: final test run, 1 run on the frozen commit `final-v0`}}
([results/test_scoreboard.md](results/test_scoreboard.md))

## Limits

- English only, simulated scenarios, one speaker reading a script.
- Misheard names are not mapped to the site's subcontractor list.
- Follow-up answers are one typed line per field; voice and free-text answers are not parsed.
- The 3-question cap can drop weather when tasks need all 3 questions.
- Groq free tier: 200k tokens per day for the extraction model (about 37 diaries), refilled
  gradually over 24 h.
- No login, deploy, mobile app or PDF export.

## Roadmap

See [docs/roadmap.md](docs/roadmap.md). Next up: a Whisper prompt with site and company
names (against the 4.4% baseline), an error rate for names and numbers only, and a pure
answer-merge step so the UI doesn't fake terminal input.

## Repo layout

| Path | Contents |
|---|---|
| `app.py` | Local Gradio demo page |
| `prototype/` | Pipeline: transcribe, extract, evidence check, questions, merge, render |
| `eval/` | Dev scoreboard, WER, final test run (`run_final.py`) |
| `data/` | Diary schema, dev scenarios, audio-to-reference map (holdout kept apart) |
| `results/` | Scoreboards, WER, token budget |
| `docs/` | Decisions log and roadmap |
