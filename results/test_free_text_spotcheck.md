# Free-text verdicts to hand-check

Sampled with a fixed seed from the ask-off verdicts of all runs. Rule: correct when ≥ 50% of gold content words are found (frozen; not tuned).
Fill the last column with ok / not ok.

Note: 19/20 auto-judged, not hand-checked.

| # | Scenario | Run | Field | Gold | Extracted | Recall | Verdict | Duy |
|---|---|---|---|---|---|---|---|---|
| 1 | test-001 | run1 | `work_performed[1].location` | Roof, from axis 1 | axis 1 | 0.67 | correct | |
| 2 | test-002 | run1 | `safety.incidents` | none | no incidents | 0.0 | correct | |
| 3 | test-003 | run1 | `author.value` | Mikko | Mikko | 1.0 | correct | |
| 4 | test-004 | run1 | `work_performed[0].location` | Floor 2, toilets | floor two | 0.67 | correct | |
| 5 | test-005 | run1 | `work_performed[3].what` | Fire stopping of cable penetrations | fire stopping of cable penetrations | 1.0 | correct | |
| 6 | test-006 | run1 | `work_performed[2].location` | Site roads and walkways | site roads and walkways | 1.0 | correct | |
| 7 | test-007 | run1 | `work_performed[1].location` | Gym roof | gym roof | 1.0 | correct | |
| 8 | test-008 | run1 | `next_day_plan.value` | Precast continues | Tomorrow the precast continues. | 1.0 | correct | |
| 9 | test-009 | run1 | `work_performed[0].what` | Ceiling boards, east wing | ceiling boards installed | 0.5 | correct | |
| 10 | test-010 | run1 | `work_performed[1].who` | Sub-N Fire, 2 workers | Sub-N Fire (2) | 0.75 | correct | |
| 11 | test-011 | run1 | `work_performed[1].equipment_materials` | mineral wool, knife | mineral wool and a knife | 1.0 | correct | |
| 12 | test-012 | run1 | `safety.near_misses` | none | no near misses | 0.0 | correct | |
| 13 | test-013 | run1 | `work_performed[0].who` | Sub-R Scaffolding, 3 workers | three men | 0.25 | wrong | |
| 14 | test-014 | run1 | `work_performed[2].location` | Meeting rooms | meeting rooms | 1.0 | correct | |
| 15 | test-015 | run1 | `personnel.subcontractors[1].company_or_trade` | Sub-F Cooling | Sub-F Cooling | 1.0 | correct | |
| 16 | test-016 | run1 | `work_performed[1].who` | Sub-P Doors, 3 workers | Sub-P Doors (3) | 0.75 | correct | |
| 17 | test-017 | run1 | `work_performed[0].what` | Remaining 6 windows, east facade (facade closed) | installed the remaining six windows on the east facade | 0.83 | correct | |
| 18 | test-018 | run1 | `author.value` | Mikko | Mikko | 1.0 | correct | |
| 19 | test-019 | run1 | `work_performed[0].location` | White space | white space | 1.0 | correct | |
| 20 | test-020 | run1 | `personnel.subcontractors[1].company_or_trade` | Sub-P Doors | Doors | 0.5 | correct | |
