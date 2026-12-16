"""Label the real notices by hand in batches, with the decisions made by the author.

    python scripts/hand_label_session.py show 1 25        # print rows 1 to 25 for labelling
    python scripts/hand_label_session.py record FILE.json # write the author's answers into the sheet

`show` prints each text with numbered lists of every money amount and every
date written in it, in the order they appear. The lists are made mechanically
from the text, nothing is preselected, and no label is proposed. The author
picks every value. `record` only transcribes those answers: it turns the chosen
amount into a plain number and currency, the chosen date into YYYY-MM-DD, and a
quoted cause into the exact span of the text. It never opens annotation_sheet.xlsx.

Answer file (a list, one entry per row; leave a key out when the field is empty):
    {"n": 1, "E": "D", "B": "3", "A": 1, "D": 2, "C": "phrase from the text",
     "R": 2, "S": 1, "N": "notes", "X": "reason to exclude"}
    E event type letter, B business line number, A gross loss amount pick,
    D event date pick, S discovery date pick, R recovery amount pick,
    C cause, N notes, X exclude (with its reason).
Every recorded batch is also kept in data/real/hand_answers/ as an audit trail.
"""
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import load_workbook

from aod import config
from aod.normalise import _DATE_PATTERNS, _from_match, parse_amount, text_in_source
from aod.taxonomy import BUSINESS_LINES, EVENT_TYPES

SHEET = os.path.join(config.REAL_DIR, "hand_labels.xlsx")
AUDIT_DIR = os.path.join(config.REAL_DIR, "hand_answers")
EVENT_LETTERS = {chr(ord("A") + i): v for i, v in enumerate(EVENT_TYPES)}
LINE_NUMBERS = {str(i + 1): v for i, v in enumerate(BUSINESS_LINES)}
MONEY = re.compile(r"([£$])\s?(\d[\d,]*(?:\.\d+)?)(\s?(?:million|billion|bn|mn|m|k)\b)?", re.I)
COLS = ["exclude", "event_date", "discovery_date", "gross_loss_amount", "currency", "recovery_amount",
        "business_line", "cause", "event_type", "labeller_notes"]


def money_in(text):
    out = []
    for m in MONEY.finditer(text):
        value = parse_amount(m.group(2) + (m.group(3) or ""))
        if value is not None:
            out.append((m.group(0).strip(), value, "GBP" if m.group(1) == "£" else "USD"))
    return out


def dates_in(text):
    hits = []
    for pat, order in _DATE_PATTERNS:
        for m in pat.finditer(text):
            iso = _from_match(m, order)
            if iso:
                hits.append((m.start(), m.group(0), iso))
    hits.sort()
    out, seen = [], set()
    for start, raw, iso in hits:
        if not any(start >= s and start < s + len(r) for s, r in seen):
            out.append((raw, iso))
            seen.add((start, raw))
    return out


def load_rows():
    wb = load_workbook(SHEET)
    ws = wb["labels"]
    header = [c.value for c in ws[1]]
    rows = []
    for i, row in enumerate(ws.iter_rows(min_row=2), start=1):
        r = {h: c for h, c in zip(header, row)}
        if r["id"].value:
            rows.append((i, r))
    return wb, rows


def show(first, last):
    print("Event type letters: " + "  ".join("%s=%s" % kv for kv in EVENT_LETTERS.items()))
    print("Business line numbers: " + "  ".join("%s=%s" % kv for kv in LINE_NUMBERS.items()) + "  -=none")
    _, rows = load_rows()
    for n, r in rows:
        if not first <= n <= last:
            continue
        text = r["text"].value
        print("\n--- %d  %s ---" % (n, r["id"].value))
        print(text)
        money = money_in(text)
        dates = dates_in(text)
        print("  amounts: " + ("  ".join("[%d] %s" % (i, m[0]) for i, m in enumerate(money, 1)) or "(none)"))
        print("  dates:   " + ("  ".join("[%d] %s" % (i, d[0]) for i, d in enumerate(dates, 1)) or "(none)"))


def exact_span(phrase, text):
    """The span of the text that matches the phrase, with the text's own spelling."""
    words = phrase.split()
    pat = r"\s+".join(re.escape(w) for w in words)
    m = re.search(pat, text, re.I)
    return m.group(0) if m else None


def record(path):
    with open(path, encoding="utf-8") as fh:
        answers = json.load(fh)
    wb, rows = load_rows()
    by_n = dict(rows)
    problems, written = [], 0
    for a in answers:
        n = a["n"]
        r = by_n[n]
        text = r["text"].value
        money, dates = money_in(text), dates_in(text)
        vals = dict.fromkeys(COLS)
        if a.get("X"):
            vals["exclude"] = "Y"
            vals["labeller_notes"] = a["X"] + ("; " + a["N"] if a.get("N") else "")
        else:
            vals["event_type"] = EVENT_LETTERS[a["E"].upper()]
            if a.get("B") not in (None, "-", ""):
                vals["business_line"] = LINE_NUMBERS[str(a["B"])]
            if a.get("A"):
                _, value, cur = money[int(a["A"]) - 1]
                vals["gross_loss_amount"] = int(value) if value == int(value) else value
                vals["currency"] = cur
            if a.get("R"):
                _, value, cur = money[int(a["R"]) - 1]
                vals["recovery_amount"] = int(value) if value == int(value) else value
                vals["currency"] = vals["currency"] or cur
            if a.get("D"):
                vals["event_date"] = dates[int(a["D"]) - 1][1]
            if a.get("S"):
                vals["discovery_date"] = dates[int(a["S"]) - 1][1]
            if a.get("C"):
                span = exact_span(a["C"], text)
                if span is None or not text_in_source(span, text):
                    problems.append("row %d: cause not found word for word: %r" % (n, a["C"]))
                vals["cause"] = span or a["C"]
            vals["labeller_notes"] = a.get("N")
        for col, v in vals.items():
            r[col].value = v
        written += 1
    wb.save(SHEET)
    os.makedirs(AUDIT_DIR, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    with open(os.path.join(AUDIT_DIR, "answers_%s.json" % stamp), "w", encoding="utf-8") as fh:
        json.dump(answers, fh, indent=1, ensure_ascii=False)
    print("wrote %d rows into hand_labels.xlsx" % written)
    for p in problems:
        print("  ", p)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "show":
        show(int(sys.argv[2]), int(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == "record":
        record(sys.argv[2])
    else:
        sys.exit(__doc__)
