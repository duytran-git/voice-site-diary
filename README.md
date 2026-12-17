# Voice site diary

1. A site manager **speaks** the end-of-day diary instead of typing it.
2. The system returns a **structured diary** (weather, crews, work, hours, delays, safety, deliveries), and every line carries the **original quote** that was spoken.
3. Where the speech doesn't prove a value, the system **doesn't guess**. It **asks at most 3 follow-up questions**.

**Who it is for:** site managers on construction sites, who must keep a daily diary but have little time to type it at the end of a long day.

Why it matters: a site diary is evidence in delay and cost disputes. A diary that guesses a headcount wrong is worse than one that leaves it blank.

## Results

The system was tuned on a **dev set** (practice scenarios) and then tested once on a **test set** it had never seen. The diaries were scored against **gold** diaries: reference answers written by hand, treated as the correct answer.

| Metric | Better when | Dev (10 × 3 runs) | Test (20 × 1 run) |
|---|---|---|---|
| Completeness, without / with questions | higher | 76.0% / 89.5% | 85.9% / 92.3% |
| Fabricated, all values, without / with questions | lower | 0.2% / 0.2% | 0.2% / 0.0% |
| Invented | lower | 1.0% | 1.3% |
| Needed questions | higher | 90.7% | 69.2% |

What the columns mean:
- **Dev (10 × 3 runs):** 10 practice scenarios, each run 3 times, because the LLM's output can differ from run to run. The value is the average.
- **Test (20 × 1 run):** 20 unseen scenarios, run exactly once, so the result can't be improved by trying again.
- **Without / with questions:** "without" is the diary straight after extraction. "With" is the diary after the follow-up questions were answered.

What each metric means, with an example:
- **Completeness:** share of the expert's required values that the system filled correctly. 89.5% = out of every 100 values the expert expected, about 90 were filled correctly.
- **Fabricated:** a filled value with no proof. Either its quote is not found word for word in the transcript or an answer, or it is a guess at a value that should have been asked. 0.2% = about 2 in every 1,000 filled values.
- **Invented:** the gold diary leaves a field empty, but the system filled it. 1.0% = about 1 in every 100 filled values was something the expert did not record. It has one value per set because it was the same without and with questions.
- **Needed questions:** share of the questions asked that were really needed. 90.7% = about 9 in every 10 questions asked were needed. It has one value because it only exists when questions are asked.

Reading them correctly:
- **Test is not "better" than dev.** One run, n = 20. Say it "held dev level".
- **92.3% "with questions" is a ceiling.** The eval inserts the correct answer for each needed question, so it assumes the answer is given and understood perfectly.
- **69% vs 91%** is a real weakness: question choice **overfit** (fitted too closely to the data used for tuning, so it does worse on new data).

Full scoreboards: [results/dev_scoreboard.md](results/dev_scoreboard.md), [results/test_scoreboard.md](results/test_scoreboard.md), [results/wer.md](results/wer.md).

## How it works

```mermaid
flowchart TD
    A[Speech - audio file] --> B[Whisper: speech to text]
    P[Or pasted transcript] --> T
    B --> T[Transcript]
    T --> C[LLM extracts the diary<br/>gpt-oss-120b, strict JSON schema<br/>every value has a source_quote]
    C --> D[Evidence check<br/>clear values the quote does not prove]
    D --> E[Completeness check<br/>which required fields are empty]
    E --> F[At most 3 template questions, 1 round]
    F --> G[Answers stored with followup_quote]
    G --> H[Diary as JSON + Markdown<br/>lines without evidence: unconfirmed]

    classDef llm fill:#ffe0b2,stroke:#e65100,color:#000
    classDef code fill:#c8e6c9,stroke:#1b5e20,color:#000
    class B,C llm
    class D,E,F,G code
```

Orange = **LLM** (output can differ between runs). Green = **plain code** (same input, same output, every time).

| Step | Done by | What it does | Why this way |
|---|---|---|---|
| Whisper | LLM | Speech to text (`whisper-large-v3-turbo`) | Speech recognition is a job AI does well. WER (word error rate: share of words heard wrong, left out or added) 4.4% |
| Extraction | LLM | Fills the fields following a **JSON schema** (a template that fixes which fields exist and their types). Every value needs a `source_quote`: a verbatim sentence from the transcript | Understanding natural speech is something only an LLM can do |
| Evidence check | Code | Compares each value with its quote. If they don't match, the value is **cleared** | LLMs tend to fill gaps with guesses. Code can't be talked out of a rule |
| Completeness check | Code | Finds required fields that are still empty | So the system knows exactly what to ask |
| Follow-up questions | Code | Fixed question templates in priority order: safety, personnel, delays, work, weather | Testable, no tokens, and a question can't add made-up facts |
| Merge answers | Code | Stores each answer with a `followup_quote` | New values stay traceable to their source too |

Cost: 2 model calls per diary (Whisper only for audio), about 5.4k tokens for extraction. Groq free tier. In plain words: one call turns speech into text, one call turns text into the diary. A **token** is a small piece of text (roughly a short word) that LLM providers count for limits and pricing. About 5.4k tokens covers the instructions, the transcript and the reply together.

**The LLM handles language; code makes the decisions.** This is the project's agent pattern. The evidence: changing only the prompt (v3 to v4) still asked the right questions in just 2 of 5 scenarios. Adding the evidence check in code raised it to a median of 5 of 7.

## Example

https://github.com/user-attachments/assets/f8bbf21e-5aa0-4674-8cd2-7ca5727aa540

Original quote: *"...two of us supervisors, three own workers, six from Sub-E Power, and **a couple of guys from Sub-F Cooling**."*

| Step | What happens |
|---|---|
| Extraction (LLM) | Fills Sub-F Cooling = **2**, quoting the sentence above. Adds up a total of 13 |
| Evidence check (code) | "a couple" is not a number, so the **2 is cleared**. The total of 13 was built on that 2, so **13 is cleared too** |
| Follow-up (code) | "How many workers from Sub-F Cooling were on site?" |
| Merge | The user answers "2", stored with `followup_quote: "2"`. Now the 2 has real evidence |

Known miss: the speaker did say "minus twenty" (the temperature), but extraction dropped it, so the system still asks about the temperature.

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| Language | Python 3.14 | One language for pipeline, eval and demo |
| Speech to text | `whisper-large-v3-turbo` (via Groq) | Fast and accurate on English speech; WER 4.4% here |
| Extraction LLM | `openai/gpt-oss-120b` (via Groq), temperature 0 | Reads free speech and fills the diary fields |
| API provider | Groq free tier (`groq` Python library) | No cost; one key for both models |
| Structured output | Strict JSON schema (`response_format` type `json_schema`, `strict: true`) | Groq forces the reply to have exactly the diary's fields, so it can be checked by code |
| Secrets | `python-dotenv` | Loads the API key from `.env` |
| Demo UI | Gradio 6.33.0 | A local web page in a few lines of Python |
| Eval and tests | Own eval script (`eval/eval.py`), Python `unittest` | Scores against gold; tests run without API calls |
| Versioning | Git, git tags `final-v1` and `final-v1-score` | A **git tag** is a fixed label on one commit, so anyone can check which code produced the results |

## Repository map: what each file does

| Path | What it contains | Who/what uses it |
|---|---|---|
| `data/diary_schema_v0.json` | The diary template: fields, which are required, provenance rules, extraction rules | `prototype/extract.py`, the completeness check, the author |
| `data/dev_v0.json` | 10 dev scenarios: transcript, gold diary, expected questions | Prompt tuning, `eval/eval.py` |
| `data/holdout/test_v0.json` | The 20 test scenarios (the **holdout**: data kept locked away during development so the final test is fair) | Only the one final run (`eval/run_final.py`) |
| gold diaries | Stored inside each scenario (`gold_diary`), not as separate files | `eval/eval.py` |
| `data/audio_refs.json` | Maps audio files to dev transcripts | `eval/wer.py` |
| `prototype/extract.py` | The extraction prompts (`v3`, `v4`; `v4` is used) and the Groq call | Pipeline, demo, eval |
| `prototype/transcribe.py` | Speech to text with Whisper | Pipeline, demo |
| `prototype/evidence.py` | Evidence check: clears values the quote does not prove | Pipeline, demo, eval |
| `prototype/missing.py`, `followup.py`, `answers.py` | Completeness check, question templates, merging answers | Pipeline, demo, eval |
| `prototype/render.py` | Diary JSON to Markdown | Pipeline, demo |
| `prototype/pipeline.py` | Command line: audio to diary | The author |
| `prototype/test_*.py` | Unit tests (no API calls) | `unittest` |
| `eval/eval.py` | Scores the pipeline on dev (or test) and writes the scoreboards | The author |
| `eval/run_final.py` | Guarded one-time run on the test set | The author, once |
| `eval/wer.py` | Computes WER | The author |
| `results/dev_scoreboard.md`, `test_scoreboard.md` | Metric tables for dev and test | Readers |
| `results/free_text_spotcheck.md`, `test_free_text_spotcheck.md` | Manual check of free-text matches | Readers |
| `results/wer.md`, `token_budget.md` | Speech-recognition errors; token use per diary | Readers |
| `app.py`, `test_app.py` | Gradio demo page and its tests | The demo |
| `docs/decisions.md` | Design decisions and the numbers behind them | Readers |
| `docs/roadmap.md` | Ideas and the v2 plan | Readers |
| `.env` | Your Groq API key (gitignored: never committed) | `prototype/extract.py`, `prototype/transcribe.py` |

### Structured data explained

**`data/diary_schema_v0.json`** (the template). Trimmed:

```json
{
  "version": "0.2",
  "provenance": { "properties": { "source_quote": "...", "followup_quote": "..." },
                  "unconfirmed_rule": "A block with empty source_quote and no followup_quote is unconfirmed." },
  "fields": [ { "id": "date", "label": "Date", "type": "date (dd.mm.yyyy)", "required": true },
              { "id": "deliveries", "label": "Deliveries", "required": false, ... } ],
  "extraction_rules": [ "Use only information explicitly stated in the transcript or in follow-up answers.", ... ]
}
```

- `fields`: the 15 diary fields. `required: true` fields (date, site, author, weather, personnel, work performed, safety) must be filled or asked about. Optional fields (e.g. deliveries) are filled only if mentioned.
- `source_quote`: the exact words from the transcript that prove a value.
- `followup_quote`: the exact words from a follow-up answer, when the value came from a question.
- **unconfirmed**: a block with neither quote. It stays in the diary, marked as not proven.

**`data/dev_v0.json`** (dev scenarios). Trimmed, one scenario:

```json
{
  "split": "dev",
  "scenarios": [ {
    "id": "dev-001", "category": "complete",
    "transcript": "Okay, diary for Thursday the tenth of December 2026, Koivurinne Block A. ...",
    "missing_required": [],
    "gold_diary": { "date": { "value": "10.12.2026", "source_quote": "Thursday the tenth of December 2026" }, ... },
    "expected_followups": [], "must_not_ask": []
  } ]
}
```

- `category`: `complete`, `missing_info` or `noisy` (messy speech, such as self-corrections).
- `missing_required`: required values the speaker did not give, so the system should ask about them.
- `gold_diary`: the correct diary, each value with its `source_quote`.
- `expected_followups`: the questions that should be asked, with a simulated answer used by the eval.
- `must_not_ask`: questions that would be wrong to ask because the answer was already given.

The test file has the same purpose for the final test. It is not shown here.

## How it was evaluated

```mermaid
flowchart LR
    G[Gold: reference diaries<br/>written by the author as domain expert] --> S
    subgraph DEV[Dev set: 10 scenarios]
        D1[Run 3 times] --> S[Score]
        S --> D2[Change prompt and rules]
        D2 --> D1
    end
    S --> F[Freeze commit: final-v1]
    F --> T
    subgraph TEST[Test set: 20 scenarios, locked from the start]
        T[Run exactly once] --> R[Scored at final-v1-score<br/>nothing changed afterwards]
    end

    classDef locked fill:#e0e0e0,stroke:#424242,color:#000
    class T,R locked
```

- **The loop only exists inside dev.** Every prompt or rule change was based on dev scores.
- **The test set has no arrow back.** Run once, score, report. If the test set were used for fixes, its number would no longer say anything about new data.
- **Git tags** (labels pinned to a commit) prove it: `final-v1` is the code that produced the replies, `final-v1-score` is the scoring code. Checked on 14 Dec: after the tag, `results/` only gained the 2 test result files, and no existing file changed.

| Metric | Better when | Meaning |
|---|---|---|
| Completeness | higher | Share of gold's required values extracted correctly |
| Fabricated | lower | Quote not verbatim in the transcript or an answer, or a guess at a value that should have been asked |
| Invented | lower | Gold is empty, but the system filled a value |
| Needed questions | higher | Share of questions that were actually needed |
| WER | lower | Word error rate of speech recognition |

## How to run

Needs Python 3.14 and a free [Groq](https://console.groq.com) API key. The code reads the key from the `GROQ_API_KEY` environment variable, loaded from a `.env` file in the repo root (gitignored).

```bash
python3.14 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
echo "GROQ_API_KEY=..." > .env
```

Demo page (Gradio, http://127.0.0.1:7860, local only):

```bash
.venv/bin/python app.py
```

Dev eval (10 scenarios × 3 runs, calls Groq; writes `results/dev_scoreboard.md`):

```bash
.venv/bin/python eval/eval.py --runs 3
```

To rescore saved replies without calling Groq, add `--score-only`. Unit tests (no API calls):

```bash
.venv/bin/python -m unittest discover -s prototype -p "test_*.py"
```

## Limitations and v2

- **Question choice overfit:** needed questions 69% on test vs 91% on dev.
- **No retry when the JSON reply fails** to parse.
- **English only;** Finnish is not supported.
- **No deployment:** runs on a local machine only, no cloud setup.
- **No monitoring** of a running system.
- **Not tested with real users;** all data is simulated.
- **No audio in the repo;** all scenarios are provided as transcripts.

The v2 plan is in [docs/roadmap.md](docs/roadmap.md).

## Who did what

Claude Code wrote all the code. The author designed the system, wrote the task tickets, created the simulated data, wrote the gold answers, set the evaluation rules and reviewed the results.
