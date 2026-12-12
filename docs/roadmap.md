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
