"""Generate the synthetic data sets for all study seeds and write a data card.

    python scripts/make_data.py

Output: data/synthetic/seed_<seed>.jsonl and data/synthetic/data_card.json
Running it twice gives byte-identical files (checked by the SHA-256 in the card).
"""
import hashlib
import json
import os
import statistics
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aod import config
from aod.generator import GENERATOR_VERSION, eval_subset, generate
from aod.taxonomy import EXTRACT_FIELDS


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    card = {"generator_version": GENERATOR_VERSION, "seeds": config.SEEDS,
            "n_per_seed": config.N_PER_SEED, "eval_per_type": config.EVAL_PER_TYPE, "per_seed": {}}
    total = 0
    for seed in config.SEEDS:
        rows = generate(seed, config.N_PER_SEED)
        path = config.syn_path(seed)
        config.write_jsonl(path, rows)
        words = [len(r["text"].split()) for r in rows]
        subset = eval_subset(rows, config.EVAL_PER_TYPE, seed)
        card["per_seed"][str(seed)] = {
            "file": os.path.relpath(path, config.ROOT).replace("\\", "/"),
            "sha256": sha256(path),
            "n": len(rows),
            "train": sum(r["split"] == "train" for r in rows),
            "test_heldout_scenarios": sum(r["split"] == "test" for r in rows),
            "event_types": dict(Counter(r["gold"]["event_type"] for r in rows)),
            "business_lines": dict(Counter(r["gold"]["business_line"] or "(not stated)" for r in rows)),
            "scenarios_used": len({r["scenario"] for r in rows}),
            "field_stated": {f: sum(r["gold"][f] is not None for r in rows) for f in EXTRACT_FIELDS},
            "abbreviated": sum(r["abbreviated"] for r in rows),
            "with_distractors": sum(bool(r["distractors"]) for r in rows),
            "words_mean": round(statistics.mean(words), 1),
            "words_min": min(words), "words_max": max(words),
            "eval_subset_ids": [r["id"] for r in subset],
        }
        total += len(rows)
        print("seed %-5d n=%d train=%d test=%d words(mean)=%.1f sha256=%s" % (
            seed, len(rows), card["per_seed"][str(seed)]["train"],
            card["per_seed"][str(seed)]["test_heldout_scenarios"],
            card["per_seed"][str(seed)]["words_mean"], card["per_seed"][str(seed)]["sha256"][:16]))
    card["total"] = total
    with open(os.path.join(config.SYN_DIR, "data_card.json"), "w", encoding="utf-8") as fh:
        json.dump(card, fh, indent=2, sort_keys=True)
    print("total narratives:", total)


if __name__ == "__main__":
    main()
