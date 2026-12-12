# Roadmap

Ideas for later, not implemented yet.

- `equipment_on_site` needs a `source_quote` in the schema
- Retry once when JSON fails to parse
- Quote check: match whole words; numbers/dates/hours must appear in the quote
- Eval script: run each scenario several times, report the average
- LLM-worded follow-up questions (R2 uses fixed templates)
- Map misheard names (e.g. "Subaprakast") to the site's subcontractor list after extraction; keep source_quote as heard
- 3-question cap drops weather (lowest priority) when tasks take all 3 slots: dev-002 temperature missed in v4 runs 1 and 2
- Evidence check: `who` support from another sentence ("they", "our guys"), word forms ("Plumbers" vs "Plumbing"), counts quoted in a task instead of personnel; 0 hours from "no work stopped"
