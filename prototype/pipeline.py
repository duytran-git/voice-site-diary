"""One command: audio -> transcript (no vocab) -> extraction -> diary JSON.

Usage: .venv/bin/python prototype/pipeline.py data/audio/a1.mp3
Writes prototype/out/<name>.json (transcript) and prototype/out/<name>_diary.json,
prints seconds per step + total, and how many source_quotes are in the transcript.
The evidence check (prototype/evidence.py) clears values their quote does not support;
by default it also clears equipment copied from the task's `what` (--base-only: not).
"""
import argparse
import json
import sys
import time
from pathlib import Path

from checker import get_blocks, get_quotes, parse_diary, quote_in_transcript
from evidence import check_evidence
from extract import extract
from transcribe import OUT_DIR, ROOT, save_json, transcribe


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="path to an audio file, e.g. data/audio/a1.mp3")
    parser.add_argument("--base-only", action="store_true",
                        help="don't clear equipment_materials copied from the task's `what`")
    return parser.parse_args()


def run_transcribe(audio_path):
    """Transcribe without vocab prompt, save the Whisper reply, return the text."""
    data = transcribe(audio_path, prompt=None)
    if not data.get("segments"):
        sys.exit(f"Error: Groq reply has no 'segments'. Keys received: {sorted(data)}")
    save_json(data, OUT_DIR / f"{audio_path.stem}.json")
    return data["text"].strip()


def parse_or_exit(raw, raw_path):
    """Return the diary dict, or save the raw reply and stop if it is not JSON."""
    diary = parse_diary(raw)
    if diary is None:
        raw_path.write_text(raw, encoding="utf-8")
        sys.exit(f"Error: extraction did not return a JSON object. Raw reply: {raw_path}")
    return diary


def count_quotes(diary, transcript):
    """Return (quotes found, all quotes, names of blocks with no or bad quotes)."""
    found, total, problems = 0, 0, []
    for name, block in get_blocks(diary):
        quotes = get_quotes(block)
        if not quotes:
            problems.append(f"{name} (no quote)")
        for quote in quotes:
            total += 1
            if quote_in_transcript(quote, transcript):
                found += 1
            else:
                problems.append(f"{name}: {quote!r}")
    return found, total, problems


def main():
    args = parse_args()
    out_path = OUT_DIR / f"{args.audio.stem}_diary.json"
    timings = {}

    started = time.perf_counter()
    transcript = run_transcribe(args.audio)
    timings["transcribe"] = time.perf_counter() - started

    step = time.perf_counter()
    raw = extract(transcript)
    timings["extract"] = time.perf_counter() - step

    step = time.perf_counter()
    diary = parse_or_exit(raw, OUT_DIR / f"{args.audio.stem}_diary.raw.txt")
    diary, cleared = check_evidence(diary, equipment_rule=not args.base_only)
    save_json(diary, out_path)
    timings["parse+evidence+save"] = time.perf_counter() - step

    step = time.perf_counter()
    found, total, problems = count_quotes(diary, transcript)
    timings["check quotes"] = time.perf_counter() - step
    timings["TOTAL"] = time.perf_counter() - started

    print(f"Saved {out_path.relative_to(ROOT)}")
    for name, seconds in timings.items():
        print(f"{name:<20}{seconds:6.1f} s")
    print(f"{found}/{total} source_quotes found in transcript")
    for problem in problems:
        print(f"  problem: {problem}")
    for path, value, reason in cleared:
        print(f"  evidence cleared ({reason}): {path} = {value!r}")


if __name__ == "__main__":
    main()
