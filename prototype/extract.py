"""Send one transcript to a Groq LLM and return its raw reply."""
import json
from pathlib import Path

from dotenv import load_dotenv
from groq import BadRequestError, Groq

ROOT = Path(__file__).resolve().parent.parent
MODEL = "openai/gpt-oss-120b"
JSON_MODE = True  # Groq rejects replies that are not valid JSON (it can still happen: we score "no")

# Empty diary showing the model the exact shape to return.
TEMPLATE = {
    "date": {"value": "", "source_quote": ""},
    "site": {"value": "", "source_quote": ""},
    "author": {"value": "", "source_quote": ""},
    "weather": {"conditions": "", "temperature_c": None, "wind_ms": None, "source_quote": ""},
    "personnel": {
        "own_supervisors": None,
        "own_workers": None,
        "subcontractors": [{"company_or_trade": "", "workers": None}],
        "total": None,
        "total_is_computed": False,
        "source_quote": "",
    },
    "work_performed": [{
        "what": "", "who": "", "equipment_materials": "", "duration_hours": None,
        "location": "", "work_phase": "", "phase_status": "", "source_quote": "",
    }],
    "deviations_delays": [{
        "description": "", "cause": "", "impact_hours": None,
        "affected_work": "", "notified_to": "", "source_quote": "",
    }],
    "safety": {"incidents": "", "near_misses": "", "toolbox_talk": "", "source_quote": ""},
    "inspections": [{"type": "", "inspector": "", "result": "", "source_quote": ""}],
    "instructions_received": [{"from": "", "form": "", "content": "", "source_quote": ""}],
    "deliveries": [{
        "material": "", "quantity": "", "supplier": "", "on_time": None, "source_quote": "",
    }],
    "equipment_on_site": [""],
    "unusual_events": {"value": "", "source_quote": ""},
    "next_day_plan": {"value": "", "source_quote": ""},
    "attachments": {"value": "", "source_quote": ""},
}

PROMPT = """You turn a spoken construction site diary into JSON.
Follow every rule in this schema:
{schema}

Return one JSON object in exactly this shape:
{template}

- Keep all keys. Leave a value empty ("" or null) if it was not said. Use [] for an empty list.
- source_quote is copied character for character from the transcript. If the facts
  come from several places, use a list of quotes. If nothing supports the block, use "".
- There is no recording metadata and there are no follow-up answers. Leave out any
  part of the date that was not said. Do not guess it."""


def build_prompt() -> str:
    schema = json.loads((ROOT / "data" / "diary_schema_v0.json").read_text())
    for key in ("credits", "notes_for_reviewer"):  # not needed by the model
        del schema[key]
    return PROMPT.format(schema=json.dumps(schema), template=json.dumps(TEMPLATE))


def extract(transcript: str) -> str:
    load_dotenv(ROOT / ".env")  # puts GROQ_API_KEY where Groq() looks for it
    client = Groq(max_retries=5)  # the free tier limits tokens per minute, so wait and retry
    options = {"response_format": {"type": "json_object"}} if JSON_MODE else {}
    try:
        reply = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            reasoning_effort="low",
            max_completion_tokens=4000,
            messages=[
                {"role": "system", "content": build_prompt()},
                {"role": "user", "content": "Transcript:\n" + transcript},
            ],
            **options,  # adds response_format only when JSON_MODE is on
        )
    except BadRequestError as error:
        # JSON mode rejects broken JSON with this code: score it as invalid, don't crash.
        body = error.body if isinstance(error.body, dict) else {}
        details = body.get("error", {})
        if details.get("code") == "json_validate_failed":
            return details.get("failed_generation") or ""
        raise
    return reply.choices[0].message.content or ""
