"""Check the hand label sheet while it is still being filled in.

    python scripts/check_hand_labels.py

Runs the same checks as scripts/import_real_labels.py (legal category names,
dates and amounts that are written in the text, a cause that is a word-for-word
span) on data/real/hand_labels.xlsx only, plus a few consistency rules from the
labelling guide. It reads the hand sheet and nothing else: it never opens
annotation_sheet.xlsx, so the assistant's labels stay unseen, and it writes no
file, so real_labelled.jsonl and label_report.json are left as they are.
Problems are listed, never fixed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from openpyxl import load_workbook

from import_real_labels import HAND_SHEET, HAND_SOURCE, cell, load_sheet


def extra_problems(path):
    """Guide rules the import script does not check."""
    ws = load_workbook(path, data_only=True)["labels"]
    header = [c.value for c in ws[1]]
    problems = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        r = dict(zip(header, row))
        rid = r.get("id")
        if not rid:
            continue
        if cell(r.get("exclude")):
            if not cell(r.get("labeller_notes")):
                problems.append([rid, "excluded without a reason in labeller_notes"])
            continue
        if not cell(r.get("event_type")):
            continue
        has_amount = bool(cell(r.get("gross_loss_amount")) or cell(r.get("recovery_amount")))
        has_currency = bool(cell(r.get("currency")))
        if has_amount and not has_currency:
            problems.append([rid, "an amount is filled in but currency is empty"])
        if has_currency and not has_amount:
            problems.append([rid, "currency is filled in but no amount is labelled"])
        cause = cell(r.get("cause"))
        if cause and not 3 <= len(cause.split()) <= 15:
            problems.append([rid, "cause has %d words (the guide asks for 3 to 15)" % len(cause.split())])
    return problems


def main():
    if not os.path.exists(HAND_SHEET):
        sys.exit("hand_labels.xlsx does not exist; run scripts/make_hand_sheet.py first")
    records, problems, excluded, unlabelled = load_sheet(HAND_SHEET, HAND_SOURCE)
    problems = sorted(problems + extra_problems(HAND_SHEET))
    total = len(records) + excluded + unlabelled
    print("hand sheet: %d of %d rows done (%d labelled, %d excluded), %d still empty, %d problems" % (
        len(records) + excluded, total, len(records), excluded, unlabelled, len(problems)))
    for rid, msg in problems:
        print("  ", rid, "-", msg)
    if not unlabelled and not problems:
        print("complete and clean: next run python scripts/compare_labels.py, "
              "then python scripts/import_real_labels.py")


if __name__ == "__main__":
    main()
