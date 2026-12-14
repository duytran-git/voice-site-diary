# Whisper word error rate (a1-a5)

- Date: 2026-12-12
- Whisper model: whisper-large-v3-turbo (Groq, no prompt / --vocab off)
- References: dev transcripts via `data/audio_refs.json`
- Command: `.venv/bin/python eval/wer.py`
- Optimistic: author reading scripted text; real site audio will be worse.

## WER

| File | Reference | Ref words | Sub | Del | Ins | WER |
|---|---|---|---|---|---|---|
| a1 | dev-001 | 166 | 5 | 4 | 0 | 5.4% |
| a2 | dev-002 | 97 | 1 | 0 | 0 | 1.0% |
| a3 | dev-003 | 179 | 10 | 2 | 2 | 7.8% |
| a4 | dev-004 | 135 | 2 | 0 | 0 | 1.5% |
| a5 | dev-005 | 172 | 4 | 0 | 3 | 4.1% |
| **overall** | | 749 | 22 | 6 | 5 | **4.4%** |

## Normalization (both sides)

1. lowercase
2. 'm3' / 'm³' -> 'cubic metres' ('12m3' counts as '12 m3')
3. times: 'X o'clock' and 'X:00' -> 'X'; ':' or '.' between digits -> space ('7:30' -> '7 30')
4. hyphens and slashes -> space; other punctuation removed (apostrophes inside words kept)
5. number words -> digits: 0-19, tens, tens + unit ('twenty-two' -> '22', 'seven thirty' -> '7 30')
6. ordinals -> digits ('tenth', '10th' -> '10'; 'twenty-first' -> '21')
7. units: 'meter', 'meters', 'metre', 'm' -> 'metres' ('3m' counts as '3 m')
8. fillers dropped: uh, um, er, ah, hmm
9. 'ok' -> 'okay'

Known limits:

- years spoken as words ('twenty twenty-six') stay '20 26', not '2026'
- decimals: '3.5' becomes '3 5' (time rule); 'three point five' becomes '3 point 5'
- 'second' always becomes '2', also in 'metres per second' (same on both sides)
- spelling variants (centre / center) and name spellings count as errors

## Most common errors

| Count | Type | Reference | Whisper |
|---|---|---|---|
| 3 | del | sub |  |
| 2 | del | a |  |
| 2 | sub | precast | subaprakast |
| 1 | sub | koivurinne | kuyvurin |
| 1 | sub | 8 | a |
| 1 | sub | hour | tower |
| 1 | sub | koivurinne | coivirin |
| 1 | ins |  | koi |
| 1 | sub | koivurinne | virin |
| 1 | sub | c | subsea |
| 1 | del | grid |  |
| 1 | sub | a | gritted |
| 1 | sub | c | sea |
| 1 | ins |  | they |
| 1 | sub | they're | are |
