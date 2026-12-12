"""Write AI-assisted pre-labels into the annotation sheet.

    python scripts/prelabel_real.py

The labels below were proposed by an AI assistant (Claude) on 12 December 2026,
reading only the text of each notice and following Labelling_Guide.pdf. They are
proposals, not ground truth: the author checks every row and puts Y in the
column author_checked (correcting the row first where needed). The sheet
records where each label came from in the column label_source.

Each entry: id -> (event type, amount, currency, business line, cause, event date,
confidence, note). An empty string means the text does not state the field.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import load_workbook

from aod import config
from aod.taxonomy import EVENT_CODES

BL = {"RB": "Retail Banking", "CB": "Commercial Banking", "TS": "Trading and Sales", "CF": "Corporate Finance",
      "PS": "Payment and Settlement", "AS": "Agency Services", "AM": "Asset Management", "RBR": "Retail Brokerage", "": ""}

LOW = "low information: the text gives rule numbers or a general phrase only"
PENS = "the provision of unsuitable defined benefit pension transfer advice"
FINCRIME = "the risk of financial crime"
MAR3 = "market abuse, market manipulation, failing to act with integrity"
MISSELL = "a lack of fitness/propriety, mis-selling and failing to be open and co-operative"

L = {
    # ------------------------------------------------------------ FCA 2025
    "fca-2025-01": ("CPBP", 309843, "GBP", "", "breaches of market abuse related to Market Abuse Regulation", "", "medium", "individual; own-account dealing not stated"),
    "fca-2025-02": ("CPBP", 44078500, "GBP", "", "", "", "low", LOW),
    "fca-2025-03": ("CPBP", 922, "GBP", "", "unlawfully obtaining and the subsequent disclosure of personal data", "", "medium", "court fine; privacy breach"),
    "fca-2025-04": ("CPBP", 100281, "GBP", "CF", "breaches of market abuse related to Market Abuse Regulation", "", "medium", ""),
    "fca-2025-05": ("CPBP", 130, "GBP", "", "encouraging or assisting an offence to be committed in breach of the Data Protection Act", "", "medium", "court fine; privacy breach"),
    "fca-2025-06": ("CPBP", 57600, "GBP", "TS", MAR3, "", "high", ""),
    "fca-2025-07": ("CPBP", 100000, "GBP", "TS", MAR3, "", "high", ""),
    "fca-2025-08": ("CPBP", 223400, "GBP", "TS", MAR3, "", "high", ""),
    "fca-2025-09": ("EDPM", 1087300, "GBP", "TS", "breaches of PRIN 3 and MiFIR related to transaction reporting", "", "high", "failed mandatory reporting"),
    "fca-2025-10": ("CPBP", 1049500, "GBP", "", "not acting with integrity/dealing with us openly", "", "low", "integrity; dishonesty not stated (tie-break 3)"),
    "fca-2025-11": ("CPBP", 1107306.92, "GBP", "", "not acting with integrity", "", "medium", "dates in the text are tribunal and decision dates"),
    "fca-2025-12": ("CPBP", 3093600, "GBP", "", "failing to organise and control its affairs responsibly and effectively", "", "medium", "account opening controls; alternative EDPM"),
    "fca-2025-13": ("CPBP", 39314700, "GBP", "CB", "failures to identify, assess, monitor and manage adequately the money laundering risks", "2015-01-09", "high", "period stated: first day taken"),
    "fca-2025-14": ("CPBP", 10000, "GBP", "RB", "a breach of Statement of Principle 1 (Integrity)", "", "low", "integrity; dishonesty not stated; 17 December 2024 is a judgment date"),
    "fca-2025-15": ("CPBP", 21091300, "GBP", "RB", "", "", "low", LOW),
    "fca-2025-16": ("CPBP", 167325, "GBP", "CF", "being knowingly concerned in contravention of Listing Rule 1.3.3R", "", "medium", ""),
    "fca-2025-17": ("CPBP", 100950, "GBP", "CF", "being knowingly concerned in contravention of Listing Rule 1.3.3R", "", "medium", ""),
    "fca-2025-18": ("CPBP", 567584, "GBP", "RBR", "the provision of inappropriate pension transfer advice", "", "high", ""),
    "fca-2025-19": ("CPBP", 465415, "GBP", "RBR", "the provision of inappropriate pension transfer advice", "", "high", ""),
    "fca-2025-20": ("CPBP", 9245900, "GBP", "", "", "", "low", LOW + "; exact row amount taken, not the rounded 9.2 million"),
    "fca-2025-21": ("CPBP", 1662700, "GBP", "TS", FINCRIME, "", "high", ""),
    "fca-2025-22": ("EDPM", 99200, "GBP", "TS", "a failure to report transactions", "", "high", "failed mandatory reporting"),
    "fca-2025-23": ("CPBP", 288962.53, "GBP", "TS", FINCRIME, "", "high", "11 November 2024 is a judgment date"),
    # ------------------------------------------------------------ FCA 2024
    "fca-2024-01": ("CPBP", 1377968, "GBP", "RBR", "the provision of unsuitable pension transfer advice", "", "high", ""),
    "fca-2024-02": ("CPBP", 123500, "GBP", "", "trading during closed periods and for trade disclosure failings", "", "low", "manager trading in closed periods; alternative Internal Fraud"),
    "fca-2024-03": ("CPBP", 10000000, "GBP", "CF", "failure to disclose information", "", "high", ""),
    "fca-2024-04": ("CPBP", 30000000, "GBP", "CF", "failure to disclose information", "", "high", ""),
    "fca-2024-05": ("CPBP", 13031400, "GBP", "TS", "", "", "low", LOW),
    "fca-2024-06": ("CPBP", 6037, "GBP", "RBR", "failing to act with integrity", "", "medium", "integrity; dishonesty not stated"),
    "fca-2024-07": ("CPBP", 6020, "GBP", "RBR", "failing to act with integrity", "", "medium", "integrity; dishonesty not stated"),
    "fca-2024-08": ("CPBP", 16675200, "GBP", "RB", "a lack of systems and controls concerning financial crime", "", "high", ""),
    "fca-2024-09": ("CPBP", 1102879, "GBP", "", "failing to act with integrity and failing to be open and co-operative", "", "medium", "insurance sector: no Basel business line"),
    "fca-2024-10": ("CPBP", 350000, "GBP", "", "failure to disclose appropriately information to the Authority", "", "medium", "alternative EDPM (reporting duty)"),
    "fca-2024-11": ("CPBP", 5397600, "GBP", "RB", "the treatment of customers in financial difficulty", "", "high", ""),
    "fca-2024-12": ("CPBP", 10910500, "GBP", "RB", "the unfair treatment of customers", "", "high", ""),
    "fca-2024-13": ("CPBP", 28959426, "GBP", "RB", "financial crime and breaching the conditions of a Voluntary Requirement", "", "high", ""),
    "fca-2024-14": ("CPBP", 91693, "GBP", "RBR", "the reckless design and operation of a pension transfer advice model", "", "high", ""),
    "fca-2024-15": ("EDPM", 15000000, "GBP", "", "failing to act on information appropriately", "", "low", "auditor reporting duty; alternative CPBP"),
    "fca-2024-16": ("IF", 5021, "GBP", "", "a lack of honesty and integrity", "", "medium", "lack of honesty stated (tie-break 3)"),
    "fca-2024-17": ("CPBP", 276100, "GBP", "", "the unfair treatment of customers and failing to operate in accordance with permission", "", "high", ""),
    "fca-2024-18": ("CPBP", 1691259, "GBP", "RBR", "", "", "low", LOW),
    "fca-2024-19": ("CPBP", 1782343, "GBP", "RBR", "", "", "low", LOW),
    "fca-2024-20": ("CPBP", 443153, "GBP", "RBR", "", "", "low", LOW),
    "fca-2024-21": ("CPBP", 3503546, "GBP", "PS", "breaches of voluntary requirements (VREQ)", "", "medium", ""),
    "fca-2024-22": ("CPBP", 215500, "GBP", "RBR", "a failure to act with integrity and a failure to exercise due care, skill and diligence", "", "medium", ""),
    "fca-2024-23": ("CPBP", 6280100, "GBP", "RB", "the unfair treatment of customers", "", "high", ""),
    "fca-2024-24": ("CPBP", 27766200, "GBP", "TS", "", "", "low", LOW),
    "fca-2024-25": ("CPBP", 120300, "GBP", "", "a failure to act with due care, skill and integrity", "", "medium", ""),
    "fca-2024-26": ("CPBP", 897840, "GBP", "RBR", PENS, "", "high", ""),
    "fca-2024-27": ("CPBP", 31800, "GBP", "CF", "breaches of CoBS related to financial promotions", "", "medium", ""),
    # ------------------------------------------------------------ FCA 2023
    "fca-2023-01": ("CPBP", 3600, "GBP", "", "breaching the Competition Act 1998", "", "high", "competition law"),
    "fca-2023-02": ("CPBP", 11200, "GBP", "", "breaching the Competition Act 1998", "", "high", "competition law"),
    "fca-2023-03": ("CPBP", 139500, "GBP", "", "breaching the Competition Act 1998", "", "high", "competition law"),
    "fca-2023-04": ("EDPM", 11164400, "GBP", "", "the outsourcing of data processing to an intragroup entity which experienced a data breach", "", "low", "outsourcing oversight; alternative CPBP (privacy, treating customers fairly)"),
    "fca-2023-05": ("CPBP", 6470600, "GBP", "TS", "serious financial crime control failings", "", "high", ""),
    "fca-2023-06": ("CPBP", 397400, "GBP", "RBR", PENS, "", "high", ""),
    "fca-2023-07": ("CPBP", 2452700, "GBP", "TS", FINCRIME, "", "high", ""),
    "fca-2023-08": ("CPBP", 3694400, "GBP", "RBR", PENS, "", "high", ""),
    "fca-2023-09": ("CPBP", 106100, "GBP", "RBR", PENS, "", "high", ""),
    "fca-2023-10": ("CPBP", 17219300, "GBP", "TS", "", "", "low", LOW),
    "fca-2023-11": ("CPBP", 4023600, "GBP", "RB", "breaches of PRIN 3 related to Financial Crime", "", "high", ""),
    "fca-2023-12": ("CPBP", 7671800, "GBP", "CB", FINCRIME, "", "high", ""),
    # ------------------------------------------------------------ FCA 2022
    "fca-2022-01": ("CPBP", 29750000, "GBP", "RB", "failing to exercise due skill, care and diligence", "", "low", "general control failing; the text does not say what failed"),
    "fca-2022-02": ("CPBP", 10002300, "GBP", "RB", "misleading information not to be published", "", "medium", "listing rule breach; sector stated as retail bank"),
    "fca-2022-03": ("CPBP", 107793300, "GBP", "RB", FINCRIME, "", "high", ""),
    "fca-2022-04": ("CPBP", 4775200, "GBP", "TS", "market protection and wholesale conduct", "", "medium", ""),
    "fca-2022-05": ("CPBP", 2354331, "GBP", "RBR", PENS, "", "high", ""),
    "fca-2022-06": ("CPBP", 1584100, "GBP", "RB", "breaches of the Money Laundering Regulations 2007", "", "high", ""),
    "fca-2022-07": ("CPBP", 531600, "GBP", "TS", "market abuse and transaction reporting failures", "", "low", "two failures named; alternative EDPM"),
    "fca-2022-08": ("CPBP", 83600, "GBP", "TS", "the failure to ensure compliance with PRIN 3", "", "low", "individual oversight failure"),
    "fca-2022-09": ("CPBP", 69600, "GBP", "TS", "the failure to ensure compliance oversight and compliance with PRIN 3", "", "low", "individual oversight failure"),
    "fca-2022-10": ("CPBP", 67900, "GBP", "TS", "the failure to ensure compliance with PRIN 3", "", "low", "individual oversight failure"),
    "fca-2022-11": ("CPBP", 12553800, "GBP", "TS", "market protection and wholesale conduct", "", "medium", ""),
    "fca-2022-12": ("CPBP", 80000, "GBP", "", "unlawfully disclosing inside information", "", "medium", "disclosure, not own-account dealing"),
    "fca-2022-13": ("CPBP", 2038700, "GBP", "TS", FINCRIME, "", "high", ""),
    "fca-2022-14": ("CPBP", 5829900, "GBP", "CB", "breaches of the Money Laundering Regulations 2007", "", "high", ""),
    "fca-2022-15": ("CPBP", 7881700, "GBP", "", "anti-bribery and corruption and financial crime", "", "high", "insurance sector: no Basel business line"),
    "fca-2022-16": ("CPBP", 811900, "GBP", "RB", "the unfair treatment of customers acting as guarantors", "", "high", ""),
    "fca-2022-17": ("CPBP", 361071, "GBP", "RBR", MISSELL, "", "high", ""),
    "fca-2022-18": ("CPBP", 199939, "GBP", "RBR", "a lack of fitness/propriety and mis-selling", "", "high", ""),
    "fca-2022-19": ("CPBP", 482718, "GBP", "RBR", "a lack of fitness/propriety", "", "medium", ""),
    "fca-2022-20": ("CPBP", 88100, "GBP", "RBR", MISSELL, "", "high", ""),
    "fca-2022-21": ("CPBP", 42898, "GBP", "RBR", MISSELL, "", "high", ""),
    "fca-2022-22": ("CPBP", 311639, "GBP", "RBR", "mis-selling and failing to be open and co-operative", "", "high", ""),
    "fca-2022-23": ("CPBP", 230037, "GBP", "AM", "the management of conflicts of interest", "", "high", ""),
    "fca-2022-24": ("CPBP", 9103523, "GBP", "AM", "the management of conflicts of interest", "", "high", ""),
    "fca-2022-25": ("CPBP", 783800, "GBP", "CB", "financial crime in the corporate banking sector", "", "high", ""),
    "fca-2022-26": ("CPBP", 18022500, "GBP", "RB", "failing to act with integrity, governance and failing to be open and co-operative", "", "medium", "private banking mapped to Retail Banking"),
    # ------------------------------------------------------------ OCC
    "occ-2025-3": ("CPBP", "", "", "", "systemic and widespread sales practices misconduct", "", "medium", "no penalty amount in the text"),
    "occ-2024-116": ("CPBP", 450000000, "USD", "", "failed to develop and maintain a BSA/AML program", "", "high", ""),
    "occ-2024-76": ("EDPM", 75000000, "USD", "", "failure to meet remediation milestones and make sufficient and sustainable progress", "", "low", "general control deficiencies; alternative CPBP; October 7, 2020 is the date of the earlier order"),
    "occ-2024-25": ("CPBP", 250000000, "USD", "TS", "deficiencies in its trade surveillance program", "", "medium", ""),
    "occ-2024-8": ("CPBP", 65000000, "USD", "", "failure to establish effective risk management and internal controls", "", "low", "BSA and fiduciary violations named; alternative EDPM"),
    "occ-2023-141": ("CPBP", 15000000, "USD", "RB", "deficient processes for permitting consumers to regain access to their unemployment benefits", "", "high", "period given in months only"),
    "occ-2023-78": ("EDPM", 15000000, "USD", "", "failing to govern and oversee a third-party affiliate", "", "low", "vendor oversight; alternative CPBP"),
    "occ-2023-71": ("CPBP", 60000000, "USD", "RB", "assessing multiple overdraft and insufficient funds fees against customers for a single transaction", "", "high", ""),
    "occ-2023-24": ("CPBP", 17000000, "USD", "", "systemic sales practices misconduct", "", "high", "January 23, 2020 is the date of the notice of charges"),
    "occ-2022-119": ("CPBP", 6000000, "USD", "RB", "loans that were based on false or fraudulent loan information", "", "low", "who falsified is not stated; alternative Internal Fraud"),
    "occ-2022-84": ("CPBP", 125000000, "USD", "RB", "failure to adequately investigate and resolve consumer claims of unauthorized transactions", "", "high", ""),
    "occ-2022-25": ("CPBP", 60000000, "USD", "", "failed to adopt and implement a BSA/AML program", "", "high", ""),
    "occ-2021-137": ("CPBP", 1000000, "USD", "", "failed to adopt and implement a Bank Secrecy Act/Anti-Money Laundering system of internal controls", "", "high", "100 million is suspicious activity, not the penalty"),
    "occ-2021-109": ("CPBP", 4000000, "USD", "RB", "denied residents of majority minority and high minority neighborhoods in Memphis equal access to mortgage loans", "", "high", "discrimination against customers"),
    "occ-2021-95": ("EDPM", 250000000, "USD", "RB", "deficiencies in its home lending loss mitigation program", "", "low", "process failure in loan servicing; alternative CPBP"),
    "occ-2021-10": ("CPBP", 3500000, "USD", "", "systemic sales practices misconduct", "", "high", "January 23, 2020 is the date of the notice of charges"),
    "occ-2020-159": ("CPBP", 250000000, "USD", "AS", "failure to maintain adequate internal controls and internal audit over its fiduciary business", "", "low", "fiduciary business; alternative EDPM"),
    "occ-2020-135": ("CPBP", 85000000, "USD", "", "failure to implement and maintain an effective compliance risk management program", "", "medium", "consumer protection law violations named"),
    "occ-2020-134": ("EDPM", 60000000, "USD", "RB", "failure to exercise proper oversight of the 2016 decommissioning", "", "medium", "vendor oversight; wealth management mapped to Retail Banking"),
    "occ-2020-132": ("EDPM", 400000000, "USD", "", "long-standing failure to establish effective risk management and data governance programs and internal controls", "", "low", "general control deficiencies; alternative CPBP"),
    "occ-2020-101": ("EDPM", 80000000, "USD", "", "failure to establish effective risk assessment processes prior to migrating significant information technology operations", "", "low", "alternative Business Disruption and System Failures"),
    "occ-2020-5": ("EDPM", 17998510, "USD", "RB", "failed to purchase regulatory required flood insurance on behalf of borrowers", "", "medium", "exact amount taken, not the rounded 17 million; alternative CPBP"),
}


def main(force=False):
    path = os.path.join(config.REAL_DIR, "annotation_sheet.xlsx")
    wb = load_workbook(path)
    ws = wb["labels"]
    header = [c.value for c in ws[1]]
    for extra in ("label_source", "confidence", "author_checked"):
        if extra not in header:
            ws.cell(row=1, column=len(header) + 1, value=extra)
            src = ws.cell(row=1, column=1)
            dst = ws.cell(row=1, column=len(header) + 1)
            dst.font, dst.fill, dst.alignment = src.font.copy(), src.fill.copy(), src.alignment.copy()
            header.append(extra)
    col = {h: i + 1 for i, h in enumerate(header)}
    done = skipped = 0
    for row in range(2, ws.max_row + 1):
        rid = ws.cell(row=row, column=col["id"]).value
        if rid not in L:
            continue
        if ws.cell(row=row, column=col["event_type"]).value and not force:
            skipped += 1          # never overwrite a row that already has a label
            continue
        et, amount, cur, bl, cause, edate, conf, note = L[rid]
        ws.cell(row=row, column=col["event_type"], value=EVENT_CODES[et])
        ws.cell(row=row, column=col["gross_loss_amount"], value=amount if amount != "" else None)
        ws.cell(row=row, column=col["currency"], value=cur or None)
        ws.cell(row=row, column=col["business_line"], value=BL[bl] or None)
        ws.cell(row=row, column=col["cause"], value=cause or None)
        ws.cell(row=row, column=col["event_date"], value=edate or None)
        ws.cell(row=row, column=col["labeller_notes"], value=note or None)
        ws.cell(row=row, column=col["label_source"], value="AI assistant pre-label")
        ws.cell(row=row, column=col["confidence"], value=conf)
        done += 1
    ws.column_dimensions["O"].width = 22
    ws.column_dimensions["P"].width = 11
    ws.column_dimensions["Q"].width = 14
    wb.save(path)
    print("pre-labelled %d rows, left %d rows that already had a label" % (done, skipped))


if __name__ == "__main__":
    assert len(L) == 110, len(L)
    main(force="--force" in sys.argv)
