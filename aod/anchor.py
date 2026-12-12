"""The anchor-or-drop rule.

A proposed value is kept only if the quote that comes with it can be found
word for word in the source narrative. Anything else is dropped and would
become a question for the analyst.

Two matching modes are implemented:
  strict   spacing and letter case are forgiven, nothing else (the rule as it
           runs in the production agent this study is based on)
  lenient  additionally strips quotation marks wrapped around the quote and
           trailing punctuation
The study reports the strict rule. The lenient result is logged next to it so
the share of drops caused purely by wrapping characters can be read off.
"""
import re

from .normalise import is_null

_WRAP = "\"'`“”‘’"
_TRAIL = ".,;:!"


def _norm_ws(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def _lenient(s):
    s = s.strip()
    changed = True
    while changed and s:
        changed = False
        if s[0] in _WRAP:
            s, changed = s[1:], True
        if s and s[-1] in _WRAP + _TRAIL:
            s, changed = s[:-1], True
        s = s.strip()
    return s


def quote_in_source(quote, source, mode="strict"):
    """Return True when the quote is a verbatim span of the source."""
    if not isinstance(quote, str):
        return False
    q = quote if mode == "strict" else _lenient(quote)
    q = _norm_ws(q)
    return bool(q) and q in _norm_ws(source)


def gate(values, quotes, source, fields, mode="strict"):
    """Apply anchor-or-drop to the proposed values.

    values, quotes: dicts keyed by field name (raw model output).
    Returns (kept_values, decisions). decisions[field] has
      proposed    the model gave a non-null value
      kept        the value survived the rule
      reason      "kept", "no_quote" or "not_verbatim" ("" when nothing proposed)
      lenient_ok  the quote would pass the lenient matcher
    """
    kept, decisions = {}, {}
    for f in fields:
        v, q = values.get(f), quotes.get(f)
        if is_null(v):
            kept[f] = None
            decisions[f] = {"proposed": False, "kept": False, "reason": "", "lenient_ok": False}
            continue
        if is_null(q) or not isinstance(q, str):
            ok, reason, lenient_ok = False, "no_quote", False
        else:
            ok = quote_in_source(q, source, mode)
            lenient_ok = quote_in_source(q, source, "lenient")
            reason = "kept" if ok else "not_verbatim"
        kept[f] = v if ok else None
        decisions[f] = {"proposed": True, "kept": ok, "reason": reason, "lenient_ok": lenient_ok}
    return kept, decisions
