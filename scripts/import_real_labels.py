"""Read a label sheet and write the real-data test set.

    python scripts/import_real_labels.py                 # picks the sheet (see below)
    python scripts/import_real_labels.py --sheet hand
    python scripts/import_real_labels.py --sheet assistant

There are two sheets with the same columns:

    data/real/hand_labels.xlsx        labelled by hand by the author (scripts/make_hand_sheet.py)
    data/real/annotation_sheet.xlsx   labels proposed by an AI assistant (scripts/prelabel_real.py)

Default: the hand sheet is used as soon as every row in it is labelled or
excluded. Until then the assistant sheet is used, so the test set never holds
only a part of the notices. A hand sheet whose labels and notes are the same as
the assistant's, cell for cell, is a copy and not a separate labelling pass, so
it is never used as the test set.

Output: data/real/real_labelled.jsonl   same record layout as the synthetic data
        data/real/label_report.json     counts and every problem found

A row counts as labelled once its event_type is filled in. Rows marked
exclude = Y are skipped. Problems are reported, never silently fixed.
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import load_workbook

from aod import config
from aod.normalise import (dates_in_text, norm_currency, norm_label, numbers_in_text, parse_amount,
                           parse_date, text_in_source)
from aod.taxonomy import BUSINESS_LINES, EVENT_TYPES

HAND_SHEET = os.path.join(config.REAL_DIR, "hand_labels.xlsx")
ASSISTANT_SHEET = os.path.join(config.REAL_DIR, "annotation_sheet.xlsx")
HAND_SOURCE = "author, by hand"


def cell(v):
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def load_sheet(path, default_source):
    """Returns (records, problems, excluded, unlabelled)."""
    ws = load_workbook(path, data_only=True)["labels"]
    header = [c.value for c in ws[1]]
    out, problems, skipped, unlabelled = [], [], 0, 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        r = dict(zip(header, row))
        if not r.get("id"):
            continue
        if cell(r.get("exclude")):
            skipped += 1
            continue
        et_raw = cell(r.get("event_type"))
        if et_raw is None:
            unlabelled += 1
            continue
        rid, text = r["id"], r["text"]
        gold = {"event_date": None, "discovery_date": None, "gross_loss_amount": None, "currency": None,
                "recovery_amount": None, "business_line": None, "cause": None, "event_type": None}
        gold["event_type"] = norm_label(et_raw, EVENT_TYPES)
        if gold["event_type"] is None:
            problems.append([rid, "event_type not in the list: %r" % et_raw])
            continue
        for f in ("event_date", "discovery_date"):
            raw = r.get(f)
            if hasattr(raw, "isoformat"):
                raw = raw.isoformat()[:10]
            raw = cell(raw)
            if raw:
                gold[f] = parse_date(raw)
                if gold[f] is None:
                    problems.append([rid, "%s is not a date: %r" % (f, raw)])
                elif gold[f] not in dates_in_text(text):
                    problems.append([rid, "%s %s is not written in the text" % (f, gold[f])])
        for f in ("gross_loss_amount", "recovery_amount"):
            raw = cell(r.get(f))
            if raw:
                gold[f] = parse_amount(raw)
                if gold[f] is None:
                    problems.append([rid, "%s is not a number: %r" % (f, raw)])
                elif not any(abs(gold[f] - n) < 0.5 for n in numbers_in_text(text)):
                    problems.append([rid, "%s %s is not written in the text" % (f, raw)])
        raw = cell(r.get("currency"))
        if raw:
            gold["currency"] = norm_currency(raw)
            if gold["currency"] is None:
                problems.append([rid, "currency not recognised: %r" % raw])
        raw = cell(r.get("business_line"))
        if raw:
            gold["business_line"] = norm_label(raw, BUSINESS_LINES)
            if gold["business_line"] is None:
                problems.append([rid, "business_line not in the list: %r" % raw])
        raw = cell(r.get("cause"))
        if raw:
            gold["cause"] = raw
            if not text_in_source(raw, text):
                problems.append([rid, "cause is not a word-for-word span of the text"])
        source = cell(r.get("label_source")) or default_source
        out.append({"id": rid, "seed": None, "scenario": r["regulator"], "split": "real", "text": text,
                    "gold": gold, "notes": cell(r.get("labeller_notes")),
                    "label_source": source,
                    "confidence": cell(r.get("confidence")),
                    "author_checked": source == HAND_SOURCE or bool(cell(r.get("author_checked")))})
    return out, problems, skipped, unlabelled


def is_copy(hand, assistant):
    """True when the hand records repeat the assistant's labels and free-text notes.

    Nine rows in ten are enough: the assistant sheet changes a little when the author corrects
    cells in it, and a hand sheet that was copied from it earlier must still be recognised.
    Two people who label separately do not write the same notes and cause phrases.
    """
    other = {x["id"]: x for x in assistant}
    if not hand or any(x["id"] not in other for x in hand):
        return False
    free_text = sum(1 for x in hand if x["notes"] or x["gold"]["cause"])
    same = sum(1 for x in hand if x["gold"] == other[x["id"]]["gold"] and x["notes"] == other[x["id"]]["notes"])
    return free_text >= 10 and same >= 0.9 * len(hand)


COPY_MESSAGE = ("hand_labels.xlsx repeats the assistant's labels and notes, so it is a copy and not a separate "
                "labelling pass")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", choices=["auto", "hand", "assistant"], default="auto")
    args = ap.parse_args()

    use = args.sheet
    if use in ("auto", "hand"):
        if not os.path.exists(HAND_SHEET):
            if use == "hand":
                sys.exit("hand_labels.xlsx does not exist; run scripts/make_hand_sheet.py first")
            use = "assistant"
        else:
            out, problems, skipped, unlabelled = load_sheet(HAND_SHEET, HAND_SOURCE)
            if unlabelled:
                print("hand sheet: %d rows labelled, %d still empty" % (len(out), unlabelled))
                for p in problems[:30]:
                    print("  ", p[0], "-", p[1])
                if use == "hand":
                    sys.exit("the hand sheet is not complete, so the test set was left as it is")
                print("the hand sheet is not complete yet: using the assistant sheet")
                use = "assistant"
            elif is_copy(out, load_sheet(ASSISTANT_SHEET, "author")[0]):
                if use == "hand":
                    sys.exit(COPY_MESSAGE + "; the test set was left as it is")
                print(COPY_MESSAGE + ": using the assistant sheet")
                use = "assistant"
            else:
                use = "hand"
    if use == "assistant":
        out, problems, skipped, unlabelled = load_sheet(ASSISTANT_SHEET, "author")

    config.write_jsonl(os.path.join(config.REAL_DIR, "real_labelled.jsonl"), out)
    report = {
        "sheet": "hand_labels.xlsx" if use == "hand" else "annotation_sheet.xlsx",
        "labelled": len(out), "excluded": skipped, "not_yet_labelled": unlabelled,
        "label_sources": dict(Counter(x["label_source"] for x in out)),
        "checked_by_author": sum(x["author_checked"] for x in out),
        "confidence": dict(Counter(x["confidence"] or "(none)" for x in out)),
        "event_types": dict(Counter(x["gold"]["event_type"] for x in out)),
        "business_lines": dict(Counter(x["gold"]["business_line"] or "(not stated)" for x in out)),
        "problems": problems,
    }
    with open(os.path.join(config.REAL_DIR, "label_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("sheet: %s | labelled %d, excluded %d, not yet labelled %d, problems %d" % (
        report["sheet"], len(out), skipped, unlabelled, len(problems)))
    for p in problems[:30]:
        print("  ", p[0], "-", p[1])


if __name__ == "__main__":
    main()
