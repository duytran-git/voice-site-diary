"""Transcribe one audio file with Groq Whisper and save the segments as JSON.

Usage: .venv/bin/python prototype/transcribe.py data/audio/a1.mp3
Writes prototype/out/<audio name>.json and prints the seconds taken.
With --vocab, passes SITE_VOCAB as prompt and writes <audio name>_vocab.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "prototype" / "out"
MODEL = "whisper-large-v3-turbo"  # fallback if accuracy is poor: "whisper-large-v3"
# Fixed list of site names and trade terms, passed as Whisper's prompt only with --vocab (off by default, see docs/decisions.md).
SITE_VOCAB = (
    "Koivurinne, Sub-A Precast, Sub-B Electric, "
    "Sub-C Plumbing, hollow-core slabs, formwork, toolbox talk"
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="path to an audio file, e.g. data/audio/a1.mp3")
    parser.add_argument("--vocab", action="store_true", help="pass SITE_VOCAB as Whisper prompt")
    return parser.parse_args()


def transcribe(audio_path, prompt):
    """Send the audio to Groq Whisper and return the reply as a dict."""
    load_dotenv(ROOT / ".env")  # puts GROQ_API_KEY where Groq() looks for it
    client = Groq(max_retries=5)  # the free tier limits requests, so wait and retry
    extra = {"prompt": prompt} if prompt else {}  # only send prompt when we have one
    with open(audio_path, "rb") as audio_file:
        result = client.audio.transcriptions.create(
            file=(audio_path.name, audio_file.read()),
            model=MODEL,
            response_format="verbose_json",  # verbose_json is the format that includes segments
            timestamp_granularities=["segment"],
            language="en",
            **extra,
        )
    return result.model_dump()  # turns Groq's reply object into a plain dict


def save_json(data, out_path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def print_segments(segments):
    """Print each segment's start time and text, one per line.

    One segment looks like:
        {"id": 0, "start": 0.0, "end": 4.2, "text": " Morning, site diary for ...", ...}
    """
    for segment in segments:
        print(f"[{segment['start']:6.1f}s] {segment['text'].strip()}")


def main():
    args = parse_args()
    prompt = SITE_VOCAB if args.vocab else None
    suffix = "_vocab" if args.vocab else ""
    out_path = OUT_DIR / f"{args.audio.stem}{suffix}.json"  # .stem is the file name without ".mp3"

    started = time.perf_counter()
    data = transcribe(args.audio, prompt)
    seconds_taken = time.perf_counter() - started

    if "segments" not in data or data["segments"] is None:
        sys.exit(f"Error: Groq reply has no 'segments'. Keys received: {sorted(data)}")

    data["model"] = MODEL
    data["prompt"] = prompt
    save_json(data, out_path)

    print_segments(data["segments"])
    duration = data.get("duration")  # audio length in seconds, as reported by Whisper
    duration_text = f"{duration:.1f} s" if duration is not None else "unknown"
    print(f"Saved {out_path.relative_to(ROOT)}")
    print(f"Audio duration: {duration_text}   Transcription took: {seconds_taken:.1f} s")


if __name__ == "__main__":
    main()
