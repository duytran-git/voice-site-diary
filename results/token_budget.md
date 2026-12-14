# Groq token budget for the final test run

Computed 12.12.2026 ~17:15 from `out/eval/v4/failures.jsonl` (23 tokens-per-day 429s) and the
save times in `out/eval/v4/run*/` of the dev eval (`eval/eval.py --runs 3`, prompt v4,
`openai/gpt-oss-120b`). Read-only, no Groq calls. The saved replies hold no `usage`, so token
counts come from the 429 numbers. Test-set size (20 scenarios) as given by Duy; the holdout
file was not opened.

## How Groq's daily limit works: continuous refill, not a fixed reset

Every 429 says `Limit 200000, Used U, Requested R, try again in W`. For all 23 messages:

    W = (U + R - 200000) / (200000 / 86400 s)        error 0.0 s on all 23

- So TPD is a **token bucket that refills continuously at 200000 / 24 h = 2.315 tokens/s
  (8333 per hour)**. The free space grows the same way at any time of day.
- It is **not a fixed daily reset**. If it were, every wait would end at the same clock
  time. The waits ended at many different times: 14:50, 15:28, 15:29, 16:06, 16:40, 17:14.
- It is not a replay of what you used 24 h ago either: the refill rate is constant.
- Check with no calls in between: Used 198096 at 15:04:19 should drop to 197277 by 15:10:13,
  and Groq reported 197275.
- From empty, the bucket is full again after 24 h.
- There is also a per-minute limit of 8000 tokens (`x-ratelimit-limit-tokens`): about one
  scenario per minute. The SDK retries those 429s.

## Tokens per scenario (prompt + completion, one extraction call)

**Measured** from how much Used changed, after adding back the refill:

| Call | Used before | Used after | Seconds | Actual tokens |
|---|---|---|---|---|
| run3 dev-001 | 195155 (14:47:41) | 198097 (15:04:18) | 997 | 5250 |
| run3 dev-002 | 197275 (15:10:13) | 199687 (15:29:42) | 1169 | 5118 |

**All 10 dev scenarios**, using Groq's `Requested` value at 14:47:40. All 10 were asked at
the same moment. This value is within 1% of the measured 5250 for dev-001 and 9% above the
measured 5118 for dev-002, so it slightly overestimates:

| | min | avg | max | total (1 dev run, 10 scenarios) |
|---|---|---|---|---|
| tokens per scenario | 5171 (dev-008) | 5378 | 5677 (dev-003) | **53780** |

`eval.py` makes one Groq call per scenario. The `--ask on` answers are simulated, with no LLM.

## Estimates

| Job | Tokens (avg) | Tokens (max-based) | × 1.5 margin |
|---|---|---|---|
| 1 test run, 20 scenarios | 107560 | 113540 | **161340** (avg) / 170310 (max) |
| 1 dev re-check, 10 scenarios | 53780 | 56770 | 80670 |
| both | 161340 | 170310 | 242010: **more than 200000, can't fit together** |

## Earliest time the test run fits with a 1.5× margin

Assumptions:
- The dev eval finishes about **20:15 on 12.12**, with the bucket empty. It has been at the
  limit since 16:06, finishing about one scenario every 34 min.
- No Groq LLM calls after it.

Needed free space is 161340 (avg) or 170310 (max), at 8333 tokens per hour:

| | Free space | Fits 1.5× test run? |
|---|---|---|
| 13.12 09:00 (morning) | about 106000 | **no**: not even 1.0× (107560) |
| 13.12 **15:40** | 161340 | yes, with avg tokens |
| 13.12 **16:45** | 170310 | yes, with max-based tokens |
| 13.12 20:15 | 200000 (full) | yes |
| 14.12 morning | 200000 (full) | yes, the earliest *morning* that fits |

Formula, once the eval has really finished:
earliest = end time + (161340 − (200000 − Used at end)) / 8333 hours.

So:
- **The checklist's "morning" and "day 5" don't go together.** A morning run on 13.12 doesn't
  fit; the first morning with room is 14.12. Or start on 13.12 at about 16:45 or later.
- **Each extra diary costs about 5.3k tokens, which pushes the start back about 38 min.**
  That includes the a2.mp3 demo, which also needs a Whisper call, but Whisper has its own
  limit.
- **The dev re-check doesn't fit with the test run.** Running it before the test run moves
  the test start back about 6.5 h (53780 / 8333). Run it after the test run, or skip it.

## Limits of this estimate

- Test transcripts may be longer than dev ones. They were not read; max-based is the safer
  column.
- Once at the limit, Groq reports `Used 200000` (16:06, 16:40). The real amount over the
  limit can be higher, which would push the start back further. Check the Groq console
  usage page before starting (checklist step 4).
- Calls made through the same key from another session or tool also count.
