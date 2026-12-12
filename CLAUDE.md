# voice-site-diary

Turns a spoken construction site diary into a structured daily diary (JSON),
and asks follow-up questions when required information is missing.

## Scope
- Input: English audio (1–5 min) or text transcript. Output: diary JSON + Markdown.
- Pipeline: transcribe → extract per data/diary_schema_v0.json → completeness check
  → max 3 follow-up questions, 1 round → final diary.
- Free tools only: Groq (Whisper + LLM), fallback faster-whisper / Gemini free tier.
- Simulated data only. Never real site data.
- Out of scope: mobile app, login, Finnish, PDF, Procore/Congrid/Dalux, deploy.
  New ideas go to docs/roadmap.md, not code.

## Rules
- Never open, print or read data/holdout/test_v0.json. Only eval/run_final.py
  may load it, once, on day 5, when Duy asks.
- Never invoke eval/run_final.py without --dry-run. Only Duy starts the real run.
- Every diary line must have a verbatim source_quote, or be marked "unconfirmed".
  Never invent dates, headcounts or hours.
- Tune prompts on data/dev_v0.json only.
- Secrets live in .env; never commit or print them.
- Show a plan before editing files. Keep functions small.
- Claude writes all code. Owner decides design and reviews results.
- Don't change scope or the schema without Duy's approval.

## Holdout: hard stop

`data/holdout/test_v0.json` is the holdout set. **Do not read it except in the
final eval run (day 5), and only when Duy explicitly starts that run.**

- "Read" covers opening, searching, parsing, summarising or diffing it,
  including through scripts, subagents or `git show`.
- Exclude `data/holdout/` from every recursive search or read of the repo.
- If its contents appear by accident, stop and tell Duy.
- Never use its contents for tuning prompts or code.

## Final test run

The one run on `data/holdout/test_v0.json`. Only Duy starts it, on day 5.
Claude does not run `eval/run_final.py` without `--dry-run`.

1. Freeze: dev work done, everything committed, then tag the frozen commit:
   `git tag final-v0` (the run refuses without a `final-*` tag on HEAD or with
   uncommitted changes in `eval/`, `prototype/` or the schema).
2. Dry run: `.venv/bin/python eval/run_final.py --dry-run` prints PASS for all
   checks and no TODO lines. It only checks paths and flags; it never opens the file.
3. Morning: start it in the morning, so Groq's daily token budget is fresh and Duy
   can watch it.
4. Token budget (manual, no code: the API does not report daily remaining tokens):
   open the Groq console usage page and check that today's remaining tokens for
   the model cover at least one full dev run (`eval/eval.py --runs 1`).
5. One run: `.venv/bin/python eval/run_final.py` (always `--set test --runs 1`).
   It refuses if `results/test_scoreboard.md` already exists.
6. After: commit `results/test_scoreboard.md` and
   `results/test_free_text_spotcheck.md`. No re-runs, no prompt or code tuning
   on what the test set showed; ideas go to `docs/roadmap.md`.

## Repo map

| Path | Contents |
|---|---|
| `data/diary_schema_v0.json` | Diary fields, provenance and extraction rules |
| `data/dev_v0.json` | Dev split: transcripts with gold diaries |
| `data/holdout/` | Holdout set, off limits (see above) |
| `app.py`, `test_app.py` | Local Gradio demo page (reuses `prototype/`) |
| `prototype/` | Pipeline prototype (extract, evidence check, follow-up questions) |
| `eval/` | Dev scoreboard (`eval/eval.py`) |
| `results/` | `dev_scoreboard.md` (tracked), `free_text_spotcheck.md` |
| `src/`, `review/` | Empty so far, so not tracked by git |
| `out/` | Generated output, gitignored |

## Data

- `data/diary_schema_v0.json` is the source of truth for fields and extraction
  rules. Read it before writing extraction code; do not copy its rules here.
- Tune and debug on the dev split only.

## Secrets

- `.env` is gitignored. Never print, copy or commit it or its values.

## Commands

- Python: `.venv/bin/python` (3.14)
- Install: `.venv/bin/pip install -r requirements.txt`
- R1 check: `.venv/bin/python prototype/run_r1.py` (`--check-only` skips Groq)
- R2 check: `.venv/bin/python prototype/run_r2.py` (`--check-only` skips Groq and prints which saved diaries and prompt version it scores, `--show-map` prints the must_not_ask map, `--base-only` / `--no-evidence` set the evidence check (default: base + equipment rule))
- R2 rule check on gold (no Groq): `.venv/bin/python prototype/r2_gold_check.py`
- Transcribe (Groq Whisper): `.venv/bin/python prototype/transcribe.py data/audio/a1.mp3` (writes `prototype/out/a1.json`)
- Pipeline (audio -> diary): `.venv/bin/python prototype/pipeline.py data/audio/a1.mp3` (writes `prototype/out/a1_diary.json`); `--ask on` asks up to 3 follow-up questions in the terminal, merges answers with `followup_quote`, and also writes `prototype/out/a1_diary_ask.json` (same extraction, after answers)
- Compare run 2 vs current extractions (no Groq): `.venv/bin/python prototype/compare_runs.py`
- Repeat a prompt version on dev (Groq): `.venv/bin/python prototype/repeat_runs.py v4 1 2 3`; summary: `.venv/bin/python prototype/compare_runs.py --versions v3 v4`
- Evidence check on saved runs (no Groq): `.venv/bin/python prototype/compare_runs.py --evidence v4` (off / base / base + equipment rule)
- Test (no Groq): `.venv/bin/python -m unittest discover -s prototype -p "test_*.py"`
- Eval (dev scoreboard, Groq): `.venv/bin/python eval/eval.py --runs 3` (10 dev scenarios, --ask off and on, writes `results/dev_scoreboard.md` and `results/free_text_spotcheck.md`; raw replies in `out/eval/<version>/run<k>/`, resumable; on Groq's daily token limit it waits and retries, up to 6 h); `--score-only` rescores saved replies without Groq
- Eval dry run (no Groq, no data read): `.venv/bin/python eval/eval.py --dry-run [--set test]` checks paths and flags only
- Final test run: see "Final test run" above (`eval/run_final.py`, Duy starts it)
- WER (no Groq): `.venv/bin/python eval/wer.py` (Whisper transcripts in `prototype/out/a1-a5.json` vs dev transcripts mapped in `data/audio_refs.json`; writes `results/wer.md`)
- Demo page (Groq per diary: Whisper for audio + 1 extraction): `.venv/bin/python app.py` (http://127.0.0.1:7860, local only); tests (no Groq): `.venv/bin/python -m unittest test_app`
- Eval tests (no Groq): `.venv/bin/python -m unittest discover -s eval -p "test_*.py"`

## Day report template

```
DAY <n> REPORT
Done: <which task cards are done, which commits>
Numbers: <dev metrics if any, e.g. completeness 72% -> 85%>
Problems: <remaining bugs, things I don't understand yet>
Decisions: <what was chosen and why>
Questions for tomorrow: <what needs deciding>
```
