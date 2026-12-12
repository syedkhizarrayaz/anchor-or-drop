"""Prompts and JSON schemas for the two prompt families.

values  the model returns plain values (anchor-or-drop off)
anchor  every extracted value must come with a verbatim quote (anchor-or-drop on)

The instructions go in the system message and the narrative in the user
message, so the long fixed part is identical for every call.
"""
import hashlib
import json

from .taxonomy import BUSINESS_LINES, EVENT_TYPES, EXTRACT_FIELDS

_LINES = "; ".join(BUSINESS_LINES)
_TYPES = "; ".join(EVENT_TYPES)

_FIELD_HELP = [
    ("event_date", "the date the event happened, written as YYYY-MM-DD"),
    ("discovery_date", "the date the event was discovered or detected, written as YYYY-MM-DD"),
    ("gross_loss_amount", "the actual gross loss booked by the bank, as a plain number with no separators"),
    ("currency", "the three-letter ISO code of the loss amount, for example USD"),
    ("recovery_amount", "the amount recovered so far, as a plain number"),
    ("business_line", "the Basel business line of the unit where it happened, one of: " + _LINES),
    ("cause", "the root cause as stated in the narrative, in a few words"),
]

_COMMON_RULES = (
    "Rules:\n"
    "- Use only what the narrative says. If a field is not stated, give null. Never guess or estimate.\n"
    "- Other figures and dates can appear (limits, estimates, earlier cases, reference numbers, "
    "audit or meeting dates). Do not use them as the loss or as the event dates.\n"
    "- Output the JSON object only, with no explanation.\n"
)


def system_prompt(anchor):
    head = ("You read one operational-risk loss narrative written by bank staff "
            "and fill in a loss-event record.\n\n")
    if not anchor:
        body = "Return a single JSON object with exactly these keys:\n"
        for name, text in _FIELD_HELP:
            body += '- "%s": %s, or null.\n' % (name, text)
        body += '- "event_type": the Basel Level-1 event type, exactly one of: %s.\n\n' % _TYPES
        return head + body + _COMMON_RULES
    body = ("Return a single JSON object with exactly these keys. Each of the first seven keys "
            'is an object of the form {"value": ..., "quote": ...}.\n')
    for name, text in _FIELD_HELP:
        body += '- "%s": value is %s, or null.\n' % (name, text)
    body += '- "event_type": a plain string, the Basel Level-1 event type, exactly one of: %s.\n\n' % _TYPES
    body += ('The quote must be the exact words copied from the narrative that support the value, '
             'character for character, without changing or adding anything. '
             'Keep each quote short: only the few words that contain the value. '
             'If a field is not stated, set both value and quote to null.\n\n')
    return head + body + _COMMON_RULES


def user_prompt(text):
    return "Narrative:\n" + text


def _nullable(t):
    return {"type": [t, "null"]}


def json_schema(anchor):
    """JSON schema passed to Ollama for schema-constrained decoding."""
    value_types = {
        "event_date": _nullable("string"),
        "discovery_date": _nullable("string"),
        "gross_loss_amount": _nullable("number"),
        "currency": _nullable("string"),
        "recovery_amount": _nullable("number"),
        "business_line": {"type": ["string", "null"], "enum": BUSINESS_LINES + [None]},
        "cause": _nullable("string"),
    }
    props = {}
    for f in EXTRACT_FIELDS:
        if anchor:
            props[f] = {
                "type": "object",
                "properties": {"value": value_types[f], "quote": _nullable("string")},
                "required": ["value", "quote"],
            }
        else:
            props[f] = value_types[f]
    props["event_type"] = {"type": "string", "enum": EVENT_TYPES}
    return {"type": "object", "properties": props, "required": EXTRACT_FIELDS + ["event_type"]}


def prompt_hash(anchor, schema):
    """Short fingerprint of the exact instructions (and schema, when used)."""
    blob = system_prompt(anchor) + "\n" + user_prompt("{narrative}")
    if schema:
        blob += "\n" + json.dumps(json_schema(anchor), sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
