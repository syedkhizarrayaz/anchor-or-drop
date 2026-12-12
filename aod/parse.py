"""Turn raw model text into field values and quotes, and record schema problems."""
import json
import re

from .taxonomy import BUSINESS_LINES, EVENT_CODES, EVENT_TYPES, EXTRACT_FIELDS
from .normalise import is_null, norm_label

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def _load_json(text):
    s = _FENCE.sub("", text.strip())
    try:
        return json.loads(s), None
    except (json.JSONDecodeError, ValueError):
        pass
    a, b = s.find("{"), s.rfind("}")
    if a == -1 or b <= a:
        return None, "no_json"
    try:
        return json.loads(s[a:b + 1]), "extra_text"
    except (json.JSONDecodeError, ValueError):
        return None, "bad_json"


def parse_output(text, anchor):
    """Parse one model reply.

    Returns a dict with
      parsed      a JSON object could be read
      schema_ok   the object has exactly the expected structure and legal categories
      issues      list of problems found
      values      field -> raw value (None when absent)
      quotes      field -> raw quote (anchor prompts only)
      event_type  raw event type string
    """
    out = {"parsed": False, "schema_ok": False, "issues": [],
           "values": {f: None for f in EXTRACT_FIELDS},
           "quotes": {f: None for f in EXTRACT_FIELDS}, "event_type": None}
    obj, problem = _load_json(text or "")
    if obj is None:
        out["issues"].append(problem)
        return out
    if not isinstance(obj, dict):
        out["issues"].append("not_object")
        return out
    out["parsed"] = True
    if problem:
        out["issues"].append(problem)
    for f in EXTRACT_FIELDS:
        if f not in obj:
            out["issues"].append("missing:" + f)
            continue
        item = obj[f]
        if anchor:
            if isinstance(item, dict):
                out["values"][f] = item.get("value")
                out["quotes"][f] = item.get("quote")
                if "value" not in item or "quote" not in item:
                    out["issues"].append("shape:" + f)
            else:
                out["values"][f] = item
                if item is not None:
                    out["issues"].append("shape:" + f)
        else:
            if isinstance(item, dict):
                out["values"][f] = item.get("value")
                out["issues"].append("shape:" + f)
            elif isinstance(item, list):
                out["values"][f] = item[0] if item else None
                out["issues"].append("shape:" + f)
            else:
                out["values"][f] = item
    if "event_type" not in obj:
        out["issues"].append("missing:event_type")
    else:
        et = obj["event_type"]
        if isinstance(et, dict):
            et = et.get("value")
            out["issues"].append("shape:event_type")
        out["event_type"] = et
        if norm_label(et, EVENT_TYPES, EVENT_CODES) is None:
            out["issues"].append("enum:event_type")
    bl = out["values"]["business_line"]
    if not is_null(bl) and norm_label(bl, BUSINESS_LINES) is None:
        out["issues"].append("enum:business_line")
    extra = [k for k in obj if k not in EXTRACT_FIELDS and k != "event_type"]
    if extra:
        out["issues"].append("extra_keys")
    out["schema_ok"] = not out["issues"]
    return out
