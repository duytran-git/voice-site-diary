# Voice site diary

1. A site manager **speaks** the end-of-day diary instead of typing it.
2. The system returns a **structured diary** (weather, crews, work, hours, delays, safety, deliveries), and every line carries the **original quote** that was spoken.
3. Where the speech doesn't prove a value, the system **doesn't guess**. It **asks at most 3 follow-up questions**.

Why it matters: a site diary is evidence in delay and cost disputes. A diary that guesses a headcount wrong is worse than one that leaves it blank.

## Results

| | Dev (10 × 3 runs) | Test (20 × 1 run) |
|---|---|---|
| Completeness, without / with questions | 76.0% / 89.5% | 85.9% / 92.3% |
| Fabrication, all values | 0.2% / 0.2% | 0.2% / 0.0% |
| Invented | 1.0% | 1.3% |
| Needed questions | 90.7% | 69.2% |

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
| Whisper | LLM | Speech to text (`whisper-large-v3-turbo`) | Speech recognition is a job AI does well. WER (word error rate) 4.4% |
| Extraction | LLM | Fills the fields following a **JSON schema** (a template that fixes which fields exist and their types). Every value needs a `source_quote`: a verbatim sentence from the transcript | Understanding natural speech is something only an LLM can do |
| Evidence check | Code | Compares each value with its quote. If they don't match, the value is **cleared** | LLMs tend to fill gaps with guesses. Code can't be talked out of a rule |
| Completeness check | Code | Finds required fields that are still empty | So the system knows exactly what to ask |
| Follow-up questions | Code | Fixed question templates in priority order: safety, personnel, delays, work, weather | Testable, no tokens, and a question can't add made-up facts |
| Merge answers | Code | Stores each answer with a `followup_quote` | New values stay traceable to their source too |

Cost: 2 model calls per diary (Whisper only for audio), about 5.4k tokens for extraction. Groq free tier.

**The LLM handles language; code makes the decisions.** This is the project's agent pattern. The evidence: changing only the prompt (v3 to v4) still asked the right questions in just 2 of 5 scenarios. Adding the evidence check in code raised it to a median of 5 of 7.

## Example:

<img width="800" height="450" alt="audio" src="https://github.com/user-attachments/assets/5eb8fcf6-e9d2-4e79-acc9-2de9725ee080" />

Original quote: *"...two of us supervisors, three own workers, six from Sub-E Power, and **a couple of guys from Sub-F Cooling**."*

| Step | What happens |
|---|---|
| Extraction (LLM) | Fills Sub-F Cooling = **2**, quoting the sentence above. Adds up a total of 13 |
| Evidence check (code) | "a couple" is not a number, so the **2 is cleared**. The total of 13 was built on that 2, so **13 is cleared too** |
| Follow-up (code) | "How many workers from Sub-F Cooling were on site?" |
| Merge | The user answers "2", stored with `followup_quote: "2"`. Now the 2 has real evidence |

Known miss: the speaker did say "minus twenty" (the temperature), but extraction dropped it, so the system still asks about the temperature.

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

| Metric | Meaning |
|---|---|
| Completeness | Share of gold's required values extracted correctly |
| Fabricated | Quote not verbatim in the transcript or an answer, or a guess at a value that should have been asked |
| Invented | Gold is empty, but the system filled a value |
| Needed questions | Share of questions that were actually needed |
| WER | Word error rate of speech recognition |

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

Rescore saved replies without calling Groq: add `--score-only`. Unit tests (no API calls): `.venv/bin/python -m unittest discover -s prototype -p "test_*.py"`.

## Limitations and v2

- **Question choice overfit:** needed questions 69% on test vs 91% on dev.
- **No retry when the JSON reply fails** to parse.
- **English only;** Finnish is not supported.
- **No deployment:** runs on a local machine only, no cloud setup.
- **No monitoring** of a running system.
- **Not tested with real users;** all data is simulated.
- Audio files are not included in the repo; all scenarios are provided as transcripts.

The v2 plan is in [docs/roadmap.md](docs/roadmap.md).

## Who did what

Claude Code wrote all the code. The author designed the system, wrote the task tickets, created the simulated data, wrote the gold answers, set the evaluation rules and reviewed the results.
