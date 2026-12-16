"""Check the assistant's labels of the real notices against the text, on a random sample.

    python scripts/check_labels.py make      # writes data/real/check_sheet.xlsx
    python scripts/check_labels.py apply     # reads it back after the author has checked rows

make  : lists all notices in a random order fixed by the seed, each with the
        labels proposed by the AI assistant. The author works from the top and
        may stop anywhere: the rows checked so far are then a random sample of
        all notices. An existing check sheet is never overwritten.
apply : for every row with a verdict, copies any corrected cell into
        annotation_sheet.xlsx, marks the row author_checked = Y and writes
        data/real/check_report.json (rows checked, cells changed, every change
        with the old and the new value). Then run scripts/import_real_labels.py.

verdict: OK     every label in the row is right as it stands
         FIXED  the author corrected one or more cells in the row

An entry of the author that the labelling guide does not allow (for example the
date of the notice entered as the event date, or a value that is not written in
the text) is not copied into the labels. Such entries are listed, each with its
reason, in data/real/check_withdrawn.json and are repeated in the report. The
check sheet itself is left as the author saved it.
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from aod import config
from aod.taxonomy import BUSINESS_LINES, EVENT_TYPES

ASSISTANT_SHEET = os.path.join(config.REAL_DIR, "annotation_sheet.xlsx")
CHECK_SHEET = os.path.join(config.REAL_DIR, "check_sheet.xlsx")
REPORT = os.path.join(config.REAL_DIR, "check_report.json")
WITHDRAWN = os.path.join(config.REAL_DIR, "check_withdrawn.json")
FIELDS = ["event_date", "discovery_date", "gross_loss_amount", "currency", "recovery_amount",
          "business_line", "cause", "event_type"]
SEED = 42


def norm(v):
    if v is None:
        return None
    if hasattr(v, "isoformat"):
        v = v.isoformat()[:10]
    if isinstance(v, float) and v == int(v):
        v = int(v)
    s = " ".join(str(v).split())
    return s or None


def read_labels(path):
    ws = load_workbook(path)["labels"]
    header = [c.value for c in ws[1]]
    rows = []
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        r = dict(zip(header, row))
        if r.get("id"):
            r["_row"] = i
            rows.append(r)
    return ws, header, rows


def make(seed):
    if os.path.exists(CHECK_SHEET):
        print("check_sheet.xlsx already exists: left untouched so no checks are lost")
        return
    _, _, rows = read_labels(ASSISTANT_SHEET)
    rows.sort(key=lambda r: r["id"])
    random.Random(seed).shuffle(rows)

    wb = Workbook()
    ws = wb.active
    ws.title = "check"
    header = ["order", "id", "text"] + FIELDS + ["verdict", "checker_notes"]
    ws.append(header)
    for k, r in enumerate(rows, start=1):
        ws.append([k, r["id"], r["text"]] + [r.get(f) for f in FIELDS] + [None, None])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3B5C")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    widths = {"A": 7, "B": 13, "C": 90, "D": 12, "E": 12, "F": 15, "G": 9, "H": 13, "I": 22, "J": 40, "K": 36,
              "L": 10, "M": 40}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    green = PatternFill("solid", fgColor="E2F0D9")
    for row in ws.iter_rows(min_row=2, min_col=12, max_col=12):
        row[0].fill = green
    ws.freeze_panes = "D2"

    lists = wb.create_sheet("lists")
    for i, v in enumerate(EVENT_TYPES, start=1):
        lists.cell(row=i, column=1, value=v)
    for i, v in enumerate(BUSINESS_LINES, start=1):
        lists.cell(row=i, column=2, value=v)
    n = len(rows) + 1
    for dv, col in ((DataValidation(type="list", formula1='"GBP,USD"', allow_blank=True), "G"),
                    (DataValidation(type="list", formula1="=lists!$B$1:$B$%d" % len(BUSINESS_LINES),
                                    allow_blank=True), "I"),
                    (DataValidation(type="list", formula1="=lists!$A$1:$A$%d" % len(EVENT_TYPES),
                                    allow_blank=True), "K"),
                    (DataValidation(type="list", formula1='"OK,FIXED"', allow_blank=True), "L")):
        ws.add_data_validation(dv)
        dv.add("%s2:%s%d" % (col, col, n))

    how = wb.create_sheet("how_to")
    lines = [
        "How to check (full rules are in Labelling_Guide.pdf)",
        "The labels in columns D to K were proposed by an AI assistant. Your job is to check them against the text.",
        "1. Start at order 1 and go down without skipping. Stop wherever you like.",
        "2. Read the text in column C, then look at each label in columns D to K.",
        "3. An empty label means 'the text does not state this'. Check that too.",
        "4. If every label is right, choose OK in the verdict column.",
        "5. If a label is wrong, correct the cell itself, choose FIXED, and say what you changed in checker_notes.",
        "6. Dates are YYYY-MM-DD and must be written in the text. The amount is the penalty as a plain number.",
        "7. The cause must be a phrase copied from the text word for word.",
        "8. Save, close Excel, then run: python scripts/check_labels.py apply",
        "The order is random (seed %d), so the rows you finish are a random sample of all notices." % seed,
    ]
    for i, line in enumerate(lines, start=1):
        how.cell(row=i, column=1, value=line)
    how.column_dimensions["A"].width = 115
    wb.save(CHECK_SHEET)
    print("wrote", CHECK_SHEET, "with", len(rows), "notices in random order (seed %d)" % seed)


def apply(seed):
    if not os.path.exists(CHECK_SHEET):
        sys.exit("check_sheet.xlsx does not exist; run: python scripts/check_labels.py make")
    cws = load_workbook(CHECK_SHEET, data_only=True)["check"]
    chead = [c.value for c in cws[1]]
    check = [dict(zip(chead, row)) for row in cws.iter_rows(min_row=2, values_only=True) if row[1]]
    done = [r for r in check if norm(r.get("verdict"))]
    bad = [r["id"] for r in done if norm(r["verdict"]).upper() not in ("OK", "FIXED")]
    if bad:
        sys.exit("verdict must be OK or FIXED; see rows " + ", ".join(bad[:10]))
    orders = sorted(int(r["order"]) for r in done)
    from_top = orders == list(range(1, len(orders) + 1))

    wb = load_workbook(ASSISTANT_SHEET)
    ws = wb["labels"]
    header = [c.value for c in ws[1]]
    col = {name: i + 1 for i, name in enumerate(header)}
    row_of = {ws.cell(row=i, column=col["id"]).value: i for i in range(2, ws.max_row + 1)}

    # Changes from earlier runs stay in the report: after the first run the sheet already holds them.
    earlier = []
    if os.path.exists(REPORT):
        earlier = json.load(open(REPORT, encoding="utf-8")).get("changes", [])
    fixed_before = {c["id"] for c in earlier}
    withdrawn = json.load(open(WITHDRAWN, encoding="utf-8")) if os.path.exists(WITHDRAWN) else {"entries": []}
    if withdrawn.get("open"):
        sys.exit("%d entries in check_withdrawn.json still wait for the author's decision (see its 'open' list)"
                 % len(withdrawn["open"]))
    skip = {(e["id"], e["field"]): e for e in withdrawn["entries"]}
    not_taken = []
    changes, rows_changed, problems = [], 0, []
    for r in done:
        i = row_of.get(r["id"])
        if i is None:
            problems.append([r["id"], "not in annotation_sheet.xlsx"])
            continue
        touched = False
        for f in FIELDS:
            old, new = ws.cell(row=i, column=col[f]).value, r.get(f)
            if norm(old) != norm(new) and (r["id"], f) in skip:
                not_taken.append(dict(skip[(r["id"], f)], entered=norm(new)))
                continue
            if norm(old) != norm(new):
                ws.cell(row=i, column=col[f]).value = new
                changes.append({"id": r["id"], "field": f, "old": norm(old), "new": norm(new)})
                touched = True
        rows_changed += touched
        verdict = norm(r["verdict"]).upper()
        if verdict == "OK" and touched:
            problems.append([r["id"], "verdict is OK but a label cell was changed; counted as FIXED"])
        if verdict == "FIXED" and not touched and r["id"] not in fixed_before and not any(
                x["id"] == r["id"] for x in not_taken):
            problems.append([r["id"], "verdict is FIXED but no label cell differs from the assistant's label"])
        ws.cell(row=i, column=col["author_checked"]).value = "Y"
    wb.save(ASSISTANT_SHEET)

    seen = {(c["id"], c["field"]) for c in changes}
    changes = [c for c in earlier if (c["id"], c["field"]) not in seen] + changes
    checked_ids = {r["id"] for r in done}
    changes = [c for c in changes if c["id"] in checked_ids]
    per_field = {f: sum(1 for c in changes if c["field"] == f) for f in FIELDS}
    report = {"seed": seed, "notices": len(check), "rows_checked": len(done), "checked_from_the_top": from_top,
              "rows_changed": len({c["id"] for c in changes}), "cells_checked": len(done) * len(FIELDS),
              "cells_changed": len(changes), "cells_changed_per_field": per_field, "changes": changes,
              "entries_not_taken_over": len(not_taken), "not_taken_over": not_taken,
              "problems": problems}
    with open(REPORT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("rows checked: %d of %d | rows changed: %d | cells changed: %d of %d | entries not taken over: %d" % (
        len(done), len(check), report["rows_changed"], len(changes), report["cells_checked"], len(not_taken)))
    if not from_top:
        print("NOTE: the checked rows are not the first %d in the random order, so they are not a random sample. "
              "Fill the gaps from the top." % len(done))
    for p in problems[:30]:
        print("  ", p[0], "-", p[1])
    print("next: python scripts/import_real_labels.py --sheet assistant")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["make", "apply"])
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    (make if args.step == "make" else apply)(args.seed)


if __name__ == "__main__":
    main()
