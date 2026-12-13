# Test scoreboard (final)

> --ask on uses simulated gold answers; measures question choice and merge, not answer parsing.

- Date: 2026-12-13
- Prompt version: v4 (model `openai/gpt-oss-120b`, temperature 0)
- Commit: `5903175`
- Evidence check: base + equipment rule (pipeline default)
- Data: `data/holdout/test_v0.json`, 20 scenarios × 1 runs; invalid JSON replies: 0
- Command: `.venv/bin/python eval/eval.py --runs 1 --set test`

Each metric is summed over all fields of the 20 scenarios per run; mean / min / max are over the runs. Both modes score the same extraction against the full gold diary (follow-up values included). Free-text match: normalized, ≥ 50% of gold content words (threshold frozen 12.12.2026). Fabricated = filled value whose block has no quote found verbatim in the transcript or in a given answer (`equipment_on_site` has no quote and is not checked), or a guess: a value at a gold missing_required path that no answer filled (numbers, and `who` with an unsaid number); a guess is never correct. Guess rule added on day 5: not comparable with scoreboards before it (`results/dev_scoreboard_7116d6e.md`).

## Metrics

| Metric | off mean | off min | off max | on mean | on min | on max |
|---|---|---|---|---|---|---|
| Completeness (required fields correct) | 85.9% | 85.9% | 85.9% | 92.3% | 92.3% | 92.3% |
| Fabrication rate (all filled values) | 0.2% | 0.2% | 0.2% | 0.0% | 0.0% | 0.0% |
|   fabrication: date | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
|   fabrication: personnel counts | 1.3% | 1.3% | 1.3% | 0.0% | 0.0% | 0.0% |
|   fabrication: hours | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| Invented values (gold empty, filled) | 1.3% | 1.3% | 1.3% | 1.3% | 1.3% | 1.3% |
| Field F1 | 83.0% | 83.0% | 83.0% | 85.6% | 85.6% | 85.6% |
| Needed questions (% of asked) | — | — | — | 69.2% | 69.2% | 69.2% |
| Questions per diary | — | — | — | 1.30 | 1.30 | 1.30 |
| must_not_ask questions asked (count) | — | — | — | 3.00 | 3.00 | 3.00 |
| Cap drops (% of gold missing fields) | — | — | — | 0.0% | 0.0% | 0.0% |

1 must_not_ask constraint ('more than one question') not scored

## Invented values by field (sum over runs)

| Field | ask off | ask on |
|---|---|---|
| `equipment_on_site` | 3 | 3 |
| `work_performed.phase_status` | 2 | 2 |
| `work_performed.work_phase` | 2 | 2 |
| `deliveries.on_time` | 1 | 1 |

## Completeness per scenario (mean over runs)

| Scenario | ask off | ask on |
|---|---|---|
| test-001 | 95% | 95% |
| test-002 | 84% | 84% |
| test-003 | 93% | 93% |
| test-004 | 100% | 100% |
| test-005 | 100% | 100% |
| test-006 | 90% | 90% |
| test-007 | 100% | 100% |
| test-008 | 67% | 93% |
| test-009 | 71% | 82% |
| test-010 | 79% | 100% |
| test-011 | 81% | 86% |
| test-012 | 84% | 100% |
| test-013 | 67% | 71% |
| test-014 | 79% | 95% |
| test-015 | 95% | 100% |
| test-016 | 84% | 100% |
| test-017 | 88% | 94% |
| test-018 | 93% | 93% |
| test-019 | 95% | 95% |
| test-020 | 71% | 76% |
