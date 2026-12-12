"""Send one transcript to a Groq LLM and return its raw reply."""
import json
from pathlib import Path

from dotenv import load_dotenv
from groq import BadRequestError, Groq

ROOT = Path(__file__).resolve().parent.parent
MODEL = "openai/gpt-oss-120b"
RESPONSE_MODE = "strict json_schema"  # Groq forces replies to match build_schema()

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

BASE_PROMPT = """You turn a spoken construction site diary into JSON.
Follow every rule in this schema:
{schema}

Return one JSON object in exactly this shape:
{template}

- Keep all keys. Leave a value empty ("" or null) if it was not said. Use [] for an empty list.
- source_quote is copied character for character from the transcript. If the facts
  come from several places, use a list of quotes. If nothing supports the block, use "".
- There is no recording metadata and there are no follow-up answers. Leave out any
  part of the date that was not said. Do not guess it."""

RULES_V3 = """
- Fill a value only if words in the transcript state it, and those words are in the
  block's source_quote. If nothing states it, leave it empty. Never guess or infer,
  including phase_status and equipment_materials.
- Go through the transcript in order, task by task. Every task, delay, delivery and
  subcontractor that is mentioned gets its own item, even if some of its details are
  missing. Do not drop or merge any."""

RULES_V4 = """
- Fill a value only if words in the transcript state it, and those words are in the
  block's source_quote. If nothing states it, leave it empty. Never guess or infer,
  including phase_status and equipment_materials.
- A number that is spoken (e.g. 'fourteen in total') is stated, not inferred: fill it,
  and the source_quote must contain it.
- Go through the transcript in order, task by task. A task = one activity by one crew.
  Supporting measures (e.g. winter protection, heating mats, tarps for a pour) belong
  to that task, not a new one. Every task, delay, delivery and subcontractor that is
  mentioned gets its own item, even if some of its details are missing. Do not drop any."""

PROMPTS = {"v3": BASE_PROMPT + RULES_V3, "v4": BASE_PROMPT + RULES_V4}
PROMPT_VERSION = "v4"  # used by run_r1, run_r2 and pipeline; decisions.md says why


INTEGERS = {"own_supervisors", "own_workers", "workers", "total"}


def build_schema(example, key="") -> dict:
    """Turn TEMPLATE into a JSON Schema. Calls itself for nested parts."""
    if isinstance(example, dict):
        return {
            "type": "object",
            "properties": {k: build_schema(v, k) for k, v in example.items()},
            "required": list(example),  # strict mode wants every key listed
            "additionalProperties": False,
        }
    if isinstance(example, list):
        return {"type": "array", "items": build_schema(example[0])}
    if key == "source_quote":  # one quote, or a list of quotes
        return {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]}
    if isinstance(example, bool):
        return {"type": "boolean"}
    if example is None:  # a value that may be left empty (null)
        kind = "integer" if key in INTEGERS else "boolean" if key == "on_time" else "number"
        return {"type": [kind, "null"]}
    return {"type": "string"}


def build_prompt(version: str = PROMPT_VERSION) -> str:
    schema = json.loads((ROOT / "data" / "diary_schema_v0.json").read_text())
    for key in ("credits", "notes_for_reviewer"):  # not needed by the model
        del schema[key]
    return PROMPTS[version].format(schema=json.dumps(schema), template=json.dumps(TEMPLATE))


def extract(transcript: str, version: str = PROMPT_VERSION) -> str:
    load_dotenv(ROOT / ".env")  # puts GROQ_API_KEY where Groq() looks for it
    client = Groq(max_retries=5)  # the free tier limits tokens per minute, so wait and retry
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": "diary", "strict": True, "schema": build_schema(TEMPLATE)},
    }
    try:
        reply = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            reasoning_effort="low",
            max_completion_tokens=4000,
            messages=[
                {"role": "system", "content": build_prompt(version)},
                {"role": "user", "content": "Transcript:\n" + transcript},
            ],
            response_format=response_format,
        )
    except BadRequestError as error:
        # Groq rejects broken JSON with this code: score it as invalid, don't crash.
        body = error.body if isinstance(error.body, dict) else {}
        details = body.get("error", {})
        if details.get("code") == "json_validate_failed":
            return details.get("failed_generation") or ""
        raise
    return reply.choices[0].message.content or ""
