"""Build the real-data subset from the collected regulator pages.

    python scripts/build_real_subset.py

Input : data/real/sources_raw.json (text copied verbatim from FCA and OCC pages)
Output: data/real/real_notices.jsonl      one text unit per enforcement notice, no labels
        data/real/annotation_sheet.xlsx   the sheet to label by hand (not overwritten if it exists)

Text unit
  FCA  one row of the yearly fines table, written out with the table's own
       column headers: "Firm or individual fined: ... Date: ... Amount: ... Reason: ..."
  OCC  release date, title and the first two body paragraphs that are not quotations
No word is added to the regulator's text apart from those column headers.
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from aod import config
from aod.taxonomy import BUSINESS_LINES, EVENT_TYPES

LABEL_COLS = ["exclude", "event_date", "discovery_date", "gross_loss_amount", "currency",
              "recovery_amount", "business_line", "cause", "event_type", "labeller_notes"]


def fca_date(s):
    d, m, y = s.split("/")
    y = int(y)
    if y < 100:
        y += 2000
    return dt.date(y, int(m), int(d)).isoformat()


def occ_date(s):
    return dt.datetime.strptime(s, "%B %d, %Y").date().isoformat()


def build():
    raw = json.load(open(os.path.join(config.REAL_DIR, "sources_raw.json"), encoding="utf-8"))
    rows = []
    for year in sorted(raw["fca"], reverse=True):
        for i, (firm, date, amount, reason, url) in enumerate(raw["fca"][year], start=1):
            rows.append({
                "id": "fca-%s-%02d" % (year, i), "regulator": "FCA", "published": fca_date(date),
                "party": firm, "source_url": url, "listing_url": raw["fca_pages"][year],
                "text": "Firm or individual fined: %s. Date: %s. Amount: %s. Reason: %s" % (firm, date, amount, reason),
            })
    for item in raw["occ"]:
        year = item["rel"].split("-")[0]
        rows.append({
            "id": "occ-%s" % item["rel"], "regulator": "OCC", "published": occ_date(item["date"]),
            "party": item["title"],
            "source_url": "https://www.occ.gov/news-issuances/news-releases/%s/nr-occ-%s.html" % (year, item["rel"]),
            "listing_url": "https://www.occ.gov/news-events/newsroom/news-issuances-by-year/news-releases/%s-news-releases.html" % year,
            "text": "%s. %s. %s" % (item["date"], item["title"], " ".join(item["paras"])),
        })
    return rows


def write_sheet(rows, path, last_step="8. When done, run: python scripts/import_real_labels.py"):
    wb = Workbook()
    ws = wb.active
    ws.title = "labels"
    header = ["id", "regulator", "text"] + LABEL_COLS + ["source_url"]
    ws.append(header)
    for r in rows:
        ws.append([r["id"], r["regulator"], r["text"]] + [None] * len(LABEL_COLS) + [r["source_url"]])
    bold = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F3B5C")
    for c in ws[1]:
        c.font, c.fill = bold, fill
        c.alignment = Alignment(vertical="center", wrap_text=True)
    widths = {"A": 13, "B": 9, "C": 90, "D": 8, "E": 12, "F": 12, "G": 15, "H": 9, "I": 13,
              "J": 22, "K": 40, "L": 36, "M": 30, "N": 40}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "D2"

    lists = wb.create_sheet("lists")
    for i, v in enumerate(EVENT_TYPES, start=1):
        lists.cell(row=i, column=1, value=v)
    for i, v in enumerate(BUSINESS_LINES, start=1):
        lists.cell(row=i, column=2, value=v)
    n = len(rows) + 1
    dv_et = DataValidation(type="list", formula1="=lists!$A$1:$A$%d" % len(EVENT_TYPES), allow_blank=True)
    dv_bl = DataValidation(type="list", formula1="=lists!$B$1:$B$%d" % len(BUSINESS_LINES), allow_blank=True)
    dv_ex = DataValidation(type="list", formula1='"Y"', allow_blank=True)
    dv_cur = DataValidation(type="list", formula1='"GBP,USD"', allow_blank=True)
    for dv, col in ((dv_ex, "D"), (dv_cur, "H"), (dv_bl, "J"), (dv_et, "L")):
        ws.add_data_validation(dv)
        dv.add("%s2:%s%d" % (col, col, n))

    guide = wb.create_sheet("how_to")
    lines = [
        "How to fill this sheet (full rules are in Labelling_Guide.pdf)",
        "1. Read the text in column C. Fill columns D to M only from what the text says.",
        "2. Leave a cell empty when the text does not state that field. Do not look the case up elsewhere.",
        "3. Dates: write YYYY-MM-DD. The date a notice was published is not the event date.",
        "4. gross_loss_amount: the penalty or fine as a plain number (16675200). currency: GBP or USD.",
        "5. cause: copy a short phrase from the text word for word.",
        "6. business_line and event_type: choose from the drop-down lists.",
        "7. exclude: put Y when the row should not be used (give the reason in labeller_notes).",
        last_step,
    ]
    for i, line in enumerate(lines, start=1):
        guide.cell(row=i, column=1, value=line)
    guide.column_dimensions["A"].width = 110
    wb.save(path)


def main():
    rows = build()
    config.write_jsonl(os.path.join(config.REAL_DIR, "real_notices.jsonl"), rows)
    words = [len(r["text"].split()) for r in rows]
    print("notices: %d (FCA %d, OCC %d); words per text: mean %.0f, min %d, max %d" % (
        len(rows), sum(r["regulator"] == "FCA" for r in rows), sum(r["regulator"] == "OCC" for r in rows),
        sum(words) / len(words), min(words), max(words)))
    sheet = os.path.join(config.REAL_DIR, "annotation_sheet.xlsx")
    if os.path.exists(sheet):
        print("annotation_sheet.xlsx already exists: left untouched so no labels are lost")
    else:
        write_sheet(rows, sheet)
        print("wrote", sheet)


if __name__ == "__main__":
    main()
