"""Value normalisation used by the generator tests, the gate and the scorer.

Everything here is deterministic string handling. No model is involved.
"""
import datetime as _dt
import re
import string

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
_MONTH_NUM = {}
for _i, _m in enumerate(MONTHS, start=1):
    _MONTH_NUM[_m.lower()] = _i
    _MONTH_NUM[_m[:3].lower()] = _i
_MONTH_NUM["sept"] = 9

_NULL_STRINGS = {"", "null", "none", "n/a", "na", "nil", "not stated", "not specified",
                 "unknown", "not mentioned", "not available", "-"}


def is_null(x):
    """True when a model output means 'no value'."""
    if x is None:
        return True
    if isinstance(x, str) and x.strip().lower() in _NULL_STRINGS:
        return True
    return False


# ---------------------------------------------------------------- dates
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DATE_PATTERNS = [
    # 2025-03-14 or 2025/03/14
    (re.compile(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b"), ("y", "m", "d")),
    # 14 March 2025, 14-Mar-2025, 14 Mar 2025, 14th March 2025
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-]" + _MON + r"\.?,?[\s\-](\d{4})\b", re.I), ("d", "M", "y")),
    # March 14, 2025
    (re.compile(r"\b" + _MON + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I), ("M", "d", "y")),
    # 14/03/2025 or 14.03.2025 (day first)
    (re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b"), ("d", "m", "y")),
]


def _mk(y, m, d):
    try:
        return _dt.date(int(y), int(m), int(d)).isoformat()
    except (ValueError, TypeError):
        return None


def _from_match(match, order):
    parts = {}
    for key, grp in zip(order, match.groups()):
        if key == "M":
            parts["m"] = _MONTH_NUM.get(grp.lower().rstrip("."))
        else:
            parts[key] = grp
    if parts.get("m") is None:
        return None
    return _mk(parts["y"], parts["m"], parts["d"])


def dates_in_text(text):
    """All calendar dates written in the text, as a set of ISO strings."""
    found = set()
    for pat, order in _DATE_PATTERNS:
        for m in pat.finditer(text):
            iso = _from_match(m, order)
            if iso:
                found.add(iso)
    return found


def parse_date(x):
    """Normalise a model output to an ISO date string, or None."""
    if is_null(x):
        return None
    s = str(x).strip()
    for pat, order in _DATE_PATTERNS:
        m = pat.search(s)
        if m:
            iso = _from_match(m, order)
            if iso:
                return iso
    return None


# ---------------------------------------------------------------- amounts
_NUM = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(k|thousand|mn|m|million|bn|billion)?\b",
    re.I,
)
_MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}


def _num_value(num, suffix):
    v = float(num.replace(",", ""))
    if suffix:
        v *= _MULT[suffix.lower()]
    return v


def numbers_in_text(text):
    """All numbers written in the text. A number with a scale word (125k,
    1.2 million) contributes both its scaled and its bare value."""
    found = set()
    for m in _NUM.finditer(text):
        num, suf = m.group(1), m.group(2)
        try:
            found.add(round(_num_value(num, suf), 2))
            found.add(round(_num_value(num, None), 2))
        except ValueError:
            continue
    return found


def parse_amount(x):
    """Normalise a model output to a float, or None."""
    if is_null(x):
        return None
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    m = _NUM.search(str(x))
    if not m:
        return None
    try:
        return _num_value(m.group(1), m.group(2))
    except ValueError:
        return None


def amounts_equal(a, b):
    if a is None or b is None:
        return False
    return abs(a - b) <= max(0.5, 1e-9 * max(abs(a), abs(b)))


# ---------------------------------------------------------------- currency
_CUR = {
    "usd": "USD", "$": "USD", "us$": "USD", "dollar": "USD", "dollars": "USD", "us dollar": "USD", "us dollars": "USD",
    "eur": "EUR", "€": "EUR", "euro": "EUR", "euros": "EUR",
    "gbp": "GBP", "£": "GBP", "pound": "GBP", "pounds": "GBP", "sterling": "GBP", "pound sterling": "GBP",
    "pkr": "PKR", "rs": "PKR", "rs.": "PKR", "rupee": "PKR", "rupees": "PKR",
    "try": "TRY", "tl": "TRY", "lira": "TRY", "turkish lira": "TRY", "₺": "TRY",
    "aed": "AED", "dirham": "AED", "dirhams": "AED",
    "chf": "CHF", "swiss franc": "CHF", "swiss francs": "CHF", "franc": "CHF", "francs": "CHF",
}


def norm_currency(x):
    if is_null(x):
        return None
    s = str(x).strip().lower()
    if s in _CUR:
        return _CUR[s]
    for token in re.findall(r"[a-z$€£₺.]+", s):
        if token in _CUR:
            return _CUR[token]
    return None


# ---------------------------------------------------------------- labels and text
_PUNCT = str.maketrans({c: " " for c in string.punctuation})


def norm_text(s):
    s = str(s).lower().replace("&", " and ")
    s = s.translate(_PUNCT)
    return re.sub(r"\s+", " ", s).strip()


def norm_label(x, options, codes=None):
    """Map a model output to one of the allowed category names, or None."""
    if is_null(x):
        return None
    s = norm_text(x)
    table = {norm_text(o): o for o in options}
    if s in table:
        return table[s]
    if codes:
        up = str(x).strip().upper()
        if up in codes:
            return codes[up]
    return None


_ARTICLES = {"a", "an", "the"}


def _tokens(s):
    return [t for t in norm_text(s).split() if t not in _ARTICLES]


def token_f1(pred, gold):
    """SQuAD-style token overlap F1 between two short strings."""
    p, g = _tokens(pred), _tokens(gold)
    if not p or not g:
        return 0.0
    common = {}
    for t in p:
        common[t] = min(p.count(t), g.count(t))
    overlap = sum(common.values())
    if overlap == 0:
        return 0.0
    prec, rec = overlap / len(p), overlap / len(g)
    return 2 * prec * rec / (prec + rec)


def text_in_source(value, source):
    """True when the value appears word for word in the source
    (case, punctuation and spacing ignored)."""
    v = norm_text(value)
    return bool(v) and v in norm_text(source)
