# Roadmap

Ideas for later, not implemented yet.

- `equipment_on_site` needs a `source_quote` in the schema
- Retry once when JSON fails to parse
- Quote check: match whole words; numbers/dates/hours must appear in the quote
- Eval script: run each scenario several times, report the average
- LLM-worded follow-up questions (R2 uses fixed templates)
- Map misheard names (e.g. "Subaprakast") to the site's subcontractor list after extraction; keep source_quote as heard
- 3-question cap drops weather (lowest priority) when tasks take all 3 slots: dev-002 temperature missed in v4 runs 1 and 2
- Evidence check: resolve "they"/"our guys" to the crew they refer to, so `who` can be checked instead of kept
- Evidence check covers required fields only: optional fields like `work_phase` are never checked (a1 `--ask on` run, 12.12.2026: "Interior partitions" invented for the stair core formwork task)
- Voice or free-text follow-up answers (now one typed line per field, no parsing)
- Eval scorer ignores 1-letter grid references: words under 3 letters are not content words, so "Floor 4, grid A-C" vs "fourth floor" scores correct (dev-003 run 2), although the grid is missing
- Try Whisper prompt / `--vocab` with the site and company names, compared with the WER 4.4% baseline (`results/wer.md`, no prompt)
- Entity error rate: count the WER errors that hit names, companies and numbers separately from other words
- Split `answers.ask_and_merge` into pure `merge_answers(diary, answers)` + CLI prompting, so the UI doesn't fake `input()`
- `safety.toolbox_talk` filled from a safety walk (dev-004, all 3 runs): needs a rule that isn't dev-specific; a keyword rule ("toolbox") was dropped as too narrow
- `who` copies guessed numbers: dev-010 runs 1 and 3 wrote "Sub-F Cooling (2 men)" from "a couple of guys"; the vague-quantity rule clears the headcount but not the number inside `who`
- dev-010 drops the temperature ("Minus twenty this morning") in all 3 runs, so the agent asks a forbidden weather question; check whether a leading negative number word is lost in extraction
- Vague-quantity rule misses some test phrasings: personnel-count fabrication 1.3% ask off on the test set (0.0% on dev); ask on brings it to 0.0% (`results/test_scoreboard.md`)
- Question selection overfit to dev: needed questions 69% on test vs 91% on dev, and 3 must_not_ask questions asked on test (1 per run on dev)
- Eval-side right-questions metric (all needed fields asked, no must_not_ask) in `eval/eval.py`, so the test set gets it too; today it lives only in `prototype/run_r2.py`
- Log retries during generation (count and wait per scenario), not only failed calls in `failures.jsonl`
- CLI accepts a text transcript (no audio needed after clone)
- Answer boxes only accept digits; spoken numbers like 'two' are rejected (prototype/answers.py:28). Found during day 6 demo.

## v2 candidates (found on holdout, not fixed in v1)

- Question choice did not generalise (needed questions 69% test vs 91% dev).
- `who` field keeps guessed headcounts (e.g. "Sub-F Cooling (2 men)").
- Evidence check covers required fields only (`work_phase` unchecked).
- No retry on unparseable extraction JSON.

Any v2 fix needs a fresh held-out set; v1 test numbers are final and must not be used for tuning.

## Decisions (day 7)

- Demo video cancelled: scenarios are provided as transcripts only.
- Audio excluded from the repo and its history (`.gitignore` covers audio extensions in any letter case).
- final-v1 test results frozen at v1.0.
