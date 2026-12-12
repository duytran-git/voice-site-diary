# Dev scoreboard

> --ask on uses simulated gold answers; measures question choice and merge, not answer parsing.

- Date: 2026-12-12
- Prompt version: v4 (model `openai/gpt-oss-120b`, temperature 0)
- Commit: `8639976`
- Evidence check: base + equipment rule (pipeline default)
- Data: `data/dev_v0.json`, 10 scenarios × 3 runs; invalid JSON replies: 0
- Command: `.venv/bin/python eval/eval.py --runs 3`

Each metric is summed over all fields of the 10 scenarios per run; mean / min / max are over the runs. Both modes score the same extraction against the full gold diary (follow-up values included). Free-text match: normalized, ≥ 50% of gold content words (threshold frozen 12.12.2026). Fabricated = filled value whose block has no quote found verbatim in the transcript or in a given answer (`equipment_on_site` has no quote and is not checked), or a guess: a value at a gold missing_required path that no answer filled (numbers, and `who` with an unsaid number); a guess is never correct. Guess rule added on day 5: not comparable with scoreboards before it (`results/dev_scoreboard_7116d6e.md`).

## Metrics

| Metric | off mean | off min | off max | on mean | on min | on max |
|---|---|---|---|---|---|---|
| Completeness (required fields correct) | 76.6% | 74.7% | 78.1% | 89.5% | 87.1% | 91.0% |
| Fabrication rate (all filled values) | 0.2% | 0.0% | 0.4% | 0.2% | 0.0% | 0.3% |
|   fabrication: date | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
|   fabrication: personnel counts | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
|   fabrication: hours | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| Invented values (gold empty, filled) | 1.0% | 0.3% | 2.4% | 1.0% | 0.3% | 2.2% |
| Field F1 | 81.3% | 80.1% | 82.3% | 85.9% | 84.5% | 86.8% |
| Needed questions (% of asked) | — | — | — | 90.7% | 83.3% | 94.4% |
| Questions per diary | — | — | — | 1.80 | 1.80 | 1.80 |
| must_not_ask questions asked (count) | — | — | — | 1.00 | 1.00 | 1.00 |
| Cap drops (% of gold missing fields) | — | — | — | 1.1% | 0.0% | 3.4% |

## Invented values by field (sum over runs)

| Field | ask off | ask on |
|---|---|---|
| `safety.toolbox_talk` | 3 | 3 |
| `equipment_on_site` | 2 | 2 |
| `work_performed.location` | 1 | 1 |
| `work_performed.phase_status` | 1 | 1 |
| `work_performed.what` | 1 | 1 |
| `work_performed.work_phase` | 1 | 1 |

## Completeness per scenario (mean over runs)

| Scenario | ask off | ask on |
|---|---|---|
| dev-001 | 89% | 89% |
| dev-002 | 67% | 88% |
| dev-003 | 70% | 91% |
| dev-004 | 100% | 100% |
| dev-005 | 94% | 94% |
| dev-006 | 55% | 80% |
| dev-007 | 60% | 80% |
| dev-008 | 76% | 86% |
| dev-009 | 77% | 93% |
| dev-010 | 79% | 91% |
