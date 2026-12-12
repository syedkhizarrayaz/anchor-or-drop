"""Write an empty label sheet for labelling the real notices by hand.

    python scripts/make_hand_sheet.py

Output: data/real/hand_labels.xlsx

The sheet holds the notice texts and empty label columns, nothing else. It does
not contain the labels proposed by the AI assistant (those stay in
annotation_sheet.xlsx), so the hand labels are made without seeing them.
An existing hand sheet is never overwritten.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from aod import config
from build_real_subset import write_sheet


def main():
    path = os.path.join(config.REAL_DIR, "hand_labels.xlsx")
    if os.path.exists(path):
        print("hand_labels.xlsx already exists: left untouched so no labels are lost")
        return
    rows = config.read_jsonl(os.path.join(config.REAL_DIR, "real_notices.jsonl"))
    write_sheet(rows, path, last_step="8. When done, run: python scripts/compare_labels.py, then "
                                      "python scripts/import_real_labels.py")
    print("wrote", path, "with", len(rows), "notices")


if __name__ == "__main__":
    main()
