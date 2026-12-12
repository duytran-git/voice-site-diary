# Free-text verdicts to hand-check

Sampled with a fixed seed from the ask-off verdicts of all runs. Rule: correct when ≥ 50% of gold content words are found (frozen; not tuned).
Fill the last column with ok / not ok.

| # | Scenario | Run | Field | Gold | Extracted | Recall | Verdict | Duy |
|---|---|---|---|---|---|---|---|---|
| 1 | dev-001 | run2 | `work_performed[0].what` | Hollow-core slab installation | installed the hollow-core slabs | 1.0 | correct | |
| 2 | dev-001 | run3 | `safety.toolbox_talk` | working on icy decks | toolbox talk in the morning about working on icy decks | 1.0 | correct | |
| 3 | dev-002 | run2 | `work_performed[1].what` | Cable tray installation | install cable trays | 1.0 | correct | |
| 4 | dev-002 | run3 | `deviations_delays[0].cause` | Concrete pump arrived late | pump arrived late | 0.75 | correct | |
| 5 | dev-003 | run1 | `work_performed[0].what` | Wall element installation (about half done) | put up fourth floor wall elements | 0.4 | wrong | |
| 6 | dev-003 | run2 | `work_performed[1].equipment_materials` | hand tools, tower crane | hand tools and crane | 0.75 | correct | |
| 7 | dev-004 | run3 | `personnel.subcontractors[0].company_or_trade` | Sub-D Drywall | Sub-D Drywall | 1.0 | correct | |
| 8 | dev-004 | run3 | `work_performed[0].what` | Partition wall studs and boards (about half of east wing done) | put up partition wall studs and boards | 0.5 | correct | |
| 9 | dev-005 | run2 | `safety.incidents` | none | no injuries | 0.0 | correct | |
| 10 | dev-005 | run2 | `work_performed[0].who` | Sub-E Power, 8 workers | Sub-E Power (8 men) | 0.75 | correct | |
| 11 | dev-006 | run2 | `work_performed[1].what` | Temporary weather protection tent over north entrance | built temporary weather protection tent | 0.57 | correct | |
| 12 | dev-006 | run3 | `site.value` | Lehtola school extension | Lehtola school extension | 1.0 | correct | |
| 13 | dev-007 | run1 | `equipment_on_site[0]` | mobile crane | mobile crane | 1.0 | correct | |
| 14 | dev-007 | run3 | `work_performed[0].location` | Axis 10-14 | axis 10 to 14 | 1.0 | correct | |
| 15 | dev-008 | run1 | `work_performed[1].equipment_materials` | tower crane, balcony elements | tower crane | 0.5 | correct | |
| 16 | dev-008 | run3 | `work_performed[1].what` | Balcony element installation, floor 3 | balcony elements for floor three | 0.8 | correct | |
| 17 | dev-009 | run1 | `instructions_received[0].content` | Move meeting room glass wall 0.5 m towards the window; revised drawing to follow | meeting room glass wall should move half a metre towards the window | 0.64 | correct | |
| 18 | dev-009 | run1 | `work_performed[1].what` | Partition walls (about 80% done) | continued partition walls | 0.5 | correct | |
| 19 | dev-010 | run1 | `work_performed[0].who` | Sub-E Power, 6 workers | Sub-E Power (6 men) | 0.75 | correct | |
| 20 | dev-010 | run3 | `work_performed[1].what` | Pressure test of roof chilled water pipes | pressure tested the roof pipes | 0.67 | correct | |
