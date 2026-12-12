"""Regenerate the synthetic data in memory and compare with the files on disk.

    python scripts/check_data_hashes.py

Exits with an error if a seed no longer reproduces the stored narratives.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aod import config
from aod.generator import generate


def main():
    ok = True
    for seed in config.SEEDS:
        fresh = [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in generate(seed, config.N_PER_SEED)]
        with open(config.syn_path(seed), encoding="utf-8") as fh:
            stored = [line.rstrip("\n") for line in fh if line.strip()]
        same = fresh == stored
        ok = ok and same
        print("seed %-5d %s (%d narratives)" % (seed, "reproduced" if same else "DIFFERENT", len(stored)))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
