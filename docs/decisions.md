# Decisions

- Use strict json_schema: fixed invalid JSON in 1/3 dev scenarios.

## R1 values scoring rules (run 2)

Score per scenario is written as `correct/missed/wrong/invented` in
`prototype/values_ok.json`. One row = one gold leaf field (list items matched by
position). Per-row verdicts are in `prototype/verdicts_run2.json`.

1. Skip rows where gold and extraction are both empty.
2. Skip `followup_quote` and `from_metadata` rows. A gold value that exists, fully or
   partly, only thanks to a follow-up answer or recording metadata counts as correct when
   the extraction is empty or holds only the transcript part.
3. Same meaning, different words = correct.
4. Partial value (e.g. 1 of 2 items stated in the transcript) = missed.
5. Gold empty but extraction filled = invented. A value with no supporting source = invented.
6. Extraction empty while the transcript states the value = missed.
7. Gold has a value, extraction has a different value with a real supporting source = wrong
   (e.g. dev-001 work_phase "Interior partitions" for stair core formwork).

Rows decided by rules 3, 5 and 7 were checked by Duy. One override: dev-003
work_performed[1].phase_status "completed" = correct (transcript says they moved on).

Run 2 result: dev-001 31/3/1/0, dev-002 28/3/1/2, dev-003 42/8/0/1.

## Whisper vocab prompt (SITE_VOCAB)

`prototype/transcribe.py` passes a fixed list of site names and trade terms as
Whisper's `prompt` (`SITE_VOCAB`) when run with `--vocab`.
The list is fixed (no per-scenario terms) and was measured once, on a1 (Duy reading
dev-001), with whisper-large-v3-turbo:

| Error in dev-001 | Without vocab | With vocab |
|---|---|---|
| Koivurinne | Kuyvurin | Koiivurin |
| Sub-A Precast | Subaprakast | Sub-A Precast (fixed) |
| eight-hour day | A tower day | A tower day |
| metres | meters | meters |

Result: fixed 1 of 4 errors. Side effect: the prompt leaked into the text
("from the precast factory" became "from the Koivurinne, Sub-A Precast factory").
Punctuation held to the end with vocab, while without it the last 3 segments had none.
One run each, so treat this as a single measurement, not a stable result.

Vocab off by default: it inserted words not in the audio.
