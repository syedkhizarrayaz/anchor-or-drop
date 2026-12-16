"""Compare the hand labels with the labels proposed by the AI assistant.

    python scripts/compare_labels.py

Input : data/real/hand_labels.xlsx        the author's labels (gold)
        data/real/annotation_sheet.xlsx   the assistant's labels (second annotator)
Output: data/real/agreement_report.json   agreement per field, Cohen's kappa for the event type
        data/real/disagreements.xlsx      every cell where the two differ, for review
        data/real/hand_labels_first_pass.jsonl   the hand labels as they were at the first complete run

The first complete run freezes the hand labels in hand_labels_first_pass.jsonl.
The agreement of that first pass is what the paper reports. If the author then
corrects cells in hand_labels.xlsx after reading the disagreements, later runs
count how many cells were changed.

A cell agrees when both are empty or both hold the same value after
normalisation. The cause agrees when the token-overlap F1 of the two phrases is
at least 0.6, the same rule the scorer uses.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from aod import config
from aod.normalise import token_f1
from import_real_labels import (ASSISTANT_SHEET, COPY_MESSAGE, HAND_SHEET, HAND_SOURCE, is_copy,
                                load_sheet)

FIELDS = ["event_date", "discovery_date", "gross_loss_amount", "currency", "recovery_amount",
          "business_line", "cause", "event_type"]


def same(field, a, b):
    if a is None or b is None:
        return a is None and b is None
    if field == "cause":
        return token_f1(a, b) >= 0.6
    if field in ("gross_loss_amount", "recovery_amount"):
        return abs(float(a) - float(b)) < 0.5
    return a == b


def kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def agreement(hand, other):
    ids = [i for i in hand if i in other]
    per = {}
    for f in FIELDS:
        agree = sum(same(f, hand[i][f], other[i][f]) for i in ids)
        per[f] = {"agree": agree, "n": len(ids), "rate": agree / len(ids) if ids else None}
    cells = sum(v["n"] for v in per.values())
    return {
        "notices": len(ids),
        "per_field": per,
        "cells": cells, "cells_agree": sum(v["agree"] for v in per.values()),
        "event_type_kappa": kappa([(hand[i]["event_type"], other[i]["event_type"]) for i in ids]),
    }


def main():
    if not os.path.exists(HAND_SHEET):
        sys.exit("hand_labels.xlsx does not exist; run scripts/make_hand_sheet.py first")
    hand_rows, problems, excluded, unlabelled = load_sheet(HAND_SHEET, HAND_SOURCE)
    if problems:
        print("problems in the hand sheet (fix these first):")
        for p in problems:
            print("  ", p[0], "-", p[1])
    if unlabelled:
        sys.exit("hand sheet: %d rows labelled, %d still empty. Finish the sheet, then run this again."
                 % (len(hand_rows), unlabelled))
    if is_copy(hand_rows, load_sheet(ASSISTANT_SHEET, "author")[0]):
        sys.exit(COPY_MESSAGE + ". Nothing was frozen and no agreement is reported. "
                 "To have the assistant's labels checked instead, use scripts/check_labels.py.")
    asst_rows, _, _, _ = load_sheet(ASSISTANT_SHEET, "assistant")
    hand = {r["id"]: r["gold"] for r in hand_rows}
    asst = {r["id"]: r["gold"] for r in asst_rows}
    text = {r["id"]: r["text"] for r in hand_rows}

    first_path = os.path.join(config.REAL_DIR, "hand_labels_first_pass.jsonl")
    if not os.path.exists(first_path):
        config.write_jsonl(first_path, [{"id": i, "gold": g} for i, g in hand.items()])
        print("first complete pass frozen in", first_path)
    first = {r["id"]: r["gold"] for r in config.read_jsonl(first_path)}

    changed = sum(not same(f, first[i][f], hand[i][f]) for i in hand if i in first for f in FIELDS)
    report = {
        "excluded_by_author": excluded,
        "first_pass": agreement({i: g for i, g in first.items() if i in hand}, asst),
        "final": agreement(hand, asst),
        "cells_changed_after_review": changed,
    }
    with open(os.path.join(config.REAL_DIR, "agreement_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    wb = Workbook()
    ws = wb.active
    ws.title = "disagreements"
    ws.append(["id", "field", "my label", "assistant label", "text"])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3B5C")
    n = 0
    for i in hand:
        if i not in asst:
            continue
        for f in FIELDS:
            if not same(f, hand[i][f], asst[i][f]):
                ws.append([i, f, hand[i][f], asst[i][f], text[i]])
                n += 1
    for col, w in {"A": 13, "B": 18, "C": 38, "D": 38, "E": 100}.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"
    wb.save(os.path.join(config.REAL_DIR, "disagreements.xlsx"))

    fp, fin = report["first_pass"], report["final"]
    print("notices compared: %d | first pass: %d of %d cells agree (%.1f%%), event-type kappa %.2f"
          % (fp["notices"], fp["cells_agree"], fp["cells"], 100 * fp["cells_agree"] / fp["cells"],
             fp["event_type_kappa"]))
    for f in FIELDS:
        print("   %-18s first pass %5.1f%%   now %5.1f%%" % (f, 100 * fp["per_field"][f]["rate"],
                                                             100 * fin["per_field"][f]["rate"]))
    print("cells changed in the hand sheet since the first pass:", changed)
    print("disagreements now: %d (data/real/disagreements.xlsx)" % n)


if __name__ == "__main__":
    main()
