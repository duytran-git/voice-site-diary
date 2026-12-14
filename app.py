"""Local demo page: audio or pasted text -> follow-up questions -> diary with source quotes.

Usage: .venv/bin/python app.py      (opens http://127.0.0.1:7860, local only, no share link)
Groq calls per diary: Whisper (audio only) + 1 extraction. One follow-up round, max 3 questions.
All logic comes from prototype/: transcribe, extract, evidence check, questions, merge.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "prototype"))

import gradio as gr  # noqa: E402

from answers import NUMBERS, ask_and_merge, field_path, to_number  # noqa: E402
from evidence import check_evidence  # noqa: E402
from extract import extract  # noqa: E402
from followup import MAX_QUESTIONS, build_questions  # noqa: E402
from missing import find_missing  # noqa: E402
from pipeline import parse_or_exit, run_transcribe  # noqa: E402
from render import diary_to_markdown  # noqa: E402
from transcribe import OUT_DIR  # noqa: E402

BOXES = 6  # answer boxes per question (a question can target several fields)


class AnswerFeeder:
    """input_fn for ask_and_merge: hands out the prepared answers in order.
    Raises if asked for more than were prepared, so no box is read twice or out of place."""

    def __init__(self, texts: list):
        self.texts, self.used = list(texts), 0

    def __call__(self, prompt: str = "") -> str:
        if self.used >= len(self.texts):
            raise RuntimeError(f"asked for answer {self.used + 1} but only {len(self.texts)} "
                               f"were prepared (prompt: {prompt.strip()!r})")
        self.used += 1
        return self.texts[self.used - 1]

    def check_all_used(self) -> None:
        if self.used != len(self.texts):
            raise RuntimeError(f"only {self.used} of {len(self.texts)} prepared answers were read")


def no_exit(fn, *args):
    """Run a pipeline step; its sys.exit becomes an error on the page, not a server stop."""
    try:
        return fn(*args)
    except SystemExit as stop:
        raise gr.Error(str(stop.code)) from None


def get_transcript(audio, text: str) -> str:
    text = (text or "").strip()
    if audio and text:
        raise gr.Error("Give an audio file or a transcript, not both.")
    if audio:
        return no_exit(run_transcribe, Path(audio))
    if text:
        return text
    raise gr.Error("Upload an audio file or paste a transcript.")


def analyse(audio, text: str) -> dict:
    """Transcript -> extraction -> evidence check -> questions (same steps as pipeline.py)."""
    transcript = get_transcript(audio, text)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    diary = no_exit(parse_or_exit, extract(transcript), OUT_DIR / "ui_diary.raw.txt")
    diary, cleared = check_evidence(diary, equipment_rule=True)
    questions = build_questions(find_missing(diary), diary)
    return {"transcript": transcript, "diary": diary, "cleared": cleared, "questions": questions}


def prepare_answers(questions: list, grid: list) -> tuple[list, list]:
    """Box texts (question-major grid) -> answers in ask_and_merge's order, and warnings.
    A number field with a non-number answer is blanked (skipped) with a warning."""
    answers, warnings = [], []
    for q, row in zip(questions, grid):
        for target, text in zip(q["targets"], row):
            text = (text or "").strip()
            if text and field_path(target).rsplit(".", 1)[-1] in NUMBERS and to_number(text) is None:
                warnings.append(f"{target}: '{text}' is not a number, skipped")
                text = ""
            answers.append(text)
    return answers, warnings


def finish(state: dict, grid: list) -> tuple[dict, list]:
    """Merge the answers with the existing code; returns (ask_and_merge result, warnings)."""
    answers, warnings = prepare_answers(state["questions"], grid)
    feeder = AnswerFeeder(answers)
    result = ask_and_merge(state["diary"], input_fn=feeder)
    feeder.check_all_used()
    return result, warnings


def diary_view(diary: dict, state: dict, still_missing: list, warnings: list = ()) -> str:
    cleared = [f"`{path}` = {value!r} ({reason})" for path, value, reason in state["cleared"]]
    parts = ["## Diary", diary_to_markdown(diary, state["transcript"]),
             f"**Still missing:** {', '.join(still_missing) or 'none'}"]
    if cleared:
        parts.append("**Cleared by the evidence check:** " + "; ".join(cleared))
    if warnings:
        parts.append("**Warnings:** " + "; ".join(warnings))
    return "\n\n".join(parts)


def question_updates(questions: list) -> list:
    """Visibility and text for every question group, its label and its boxes."""
    groups, labels, boxes = [], [], []
    for i in range(MAX_QUESTIONS):
        q = questions[i] if i < len(questions) else None
        targets = q["targets"] if q else []
        if len(targets) > BOXES:
            raise gr.Error(f"Question {i + 1} has {len(targets)} fields; the page has {BOXES} boxes.")
        groups.append(gr.update(visible=bool(q)))
        labels.append(gr.update(value=f"**Q{i + 1}: {q['text']}**" if q else ""))
        for j in range(BOXES):
            hint = ""
            if j < len(targets):
                is_number = field_path(targets[j]).rsplit(".", 1)[-1] in NUMBERS
                hint = f"{targets[j]} ({'number, ' if is_number else ''}blank = skip)"
            boxes.append(gr.update(visible=j < len(targets), label=hint, value=""))
    return groups + labels + boxes


def on_make(audio, text):
    state = analyse(audio, text)
    if state["questions"]:
        view, diary = "_Answer the questions above, then press Submit answers._", state["diary"]
    else:
        view, diary = diary_view(state["diary"], state, find_missing(state["diary"])), state["diary"]
    submit = gr.update(visible=bool(state["questions"]), interactive=True)
    return [state, state["transcript"], *question_updates(state["questions"]), submit, view, diary]


def on_submit(state, *texts):
    if not state:
        raise gr.Error("Make a diary first.")
    grid = [list(texts[i * BOXES:(i + 1) * BOXES]) for i in range(MAX_QUESTIONS)]
    result, warnings = finish(state, grid)
    view = diary_view(result["diary"], state, result["still_missing"], warnings)
    return gr.update(interactive=False), view, result["diary"]


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="Voice site diary") as demo:
        gr.Markdown("# Voice site diary\nUpload an English site diary recording, or paste its "
                    "transcript. Simulated data only.")
        with gr.Row():
            audio = gr.Audio(sources=["upload"], type="filepath", label="Audio file")
            text = gr.Textbox(lines=8, label="...or paste a transcript")
        make = gr.Button("Make diary", variant="primary")
        transcript = gr.Textbox(label="Transcript", interactive=False)
        groups, labels, boxes = [], [], []
        for _ in range(MAX_QUESTIONS):
            with gr.Group(visible=False) as group:
                labels.append(gr.Markdown())
                boxes += [gr.Textbox(visible=False) for _ in range(BOXES)]
            groups.append(group)
        submit = gr.Button("Submit answers", visible=False)
        view = gr.Markdown()
        diary = gr.JSON(label="Diary JSON")
        state = gr.State()
        make.click(on_make, [audio, text],
                   [state, transcript, *groups, *labels, *boxes, submit, view, diary])
        submit.click(on_submit, [state, *boxes], [submit, view, diary])
    return demo


if __name__ == "__main__":
    build_ui().launch(share=False, server_name="127.0.0.1")
