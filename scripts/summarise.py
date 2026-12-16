"""Score the stored model replies and write tables and figures.

    python scripts/summarise.py --tag main

Reads results/runs/<tag>/<model>/<setting>/seed_<seed>.jsonl, scores every
reply against the gold record and writes

    results/summary_<tag>.json            all metrics, per seed and averaged
    results/tables/<tag>_settings.csv     one row per model and setting
    results/tables/<tag>_fields.csv       per-field precision/recall/F1
    results/figures/<tag>_<model>_prf.png and _risk.png

A seed is reported only when it is complete: every model has the same number
of stored replies for it in every setting that was run. A seed that is still
running is left out, so every model is scored on the same narratives.
--seeds overrides this choice.

For anchor-on settings a third arm is reported, "quotes_only": the same
replies scored without applying the rule. It separates the effect of asking
for quotes from the effect of dropping unanchored values.
"""
import argparse
import csv
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aod import config
from aod.evaluate import aggregate, process
from aod.taxonomy import EXTRACT_FIELDS

KEYS = ["precision", "recall", "f1", "hallucination_rate", "false_fill_rate", "drop_rate",
        "dropped_correct_share", "event_type_macro_f1", "event_type_accuracy",
        "schema_failure_rate", "unparsed_rate", "mean_quote_words", "kept_value_not_in_quote_rate",
        "sec_per_narrative", "output_tokens"]


def mean_sd(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, None
    return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else None)


def score_file(path, gold, anchor_prompt, apply_gate):
    # a reply for a notice that was later excluded from the labelled set has no gold record
    rows = [r for r in config.read_jsonl(path) if r["id"] in gold]
    results = [process(gold[r["id"]], r["reply"]["content"], anchor_prompt, apply_gate) for r in rows]
    m = aggregate(results)
    walls = [r["reply"]["wall_s"] for r in rows]
    toks = [r["reply"]["output_tokens"] for r in rows if r["reply"]["output_tokens"] is not None]
    # median, not mean: a laptop that sleeps in the middle of a call would distort the mean
    m["sec_per_narrative"] = statistics.median(walls) if walls else None
    m["sec_mean"] = statistics.mean(walls) if walls else None
    m["output_tokens"] = statistics.mean(toks) if toks else None
    m["errors"] = sum(1 for r in rows if r["reply"]["error"])
    m["truncated"] = sum(1 for r in rows if r["reply"]["done_reason"] == "length")
    return m


def complete_seeds(base):
    """Seeds for which every model holds the same number of replies in every setting that was run."""
    counts = {}                                   # seed -> list of reply counts, one per model and setting
    cells = 0
    for slug in sorted(os.listdir(base)):
        mdir = os.path.join(base, slug)
        if not os.path.isdir(mdir):
            continue
        for s in config.all_settings():
            sdir = os.path.join(mdir, s["id"])
            if not os.path.isdir(sdir):
                continue
            cells += 1
            for fn in os.listdir(sdir):
                seed = int(fn.split("_")[1].split(".")[0])
                counts.setdefault(seed, []).append(sum(1 for _ in open(os.path.join(sdir, fn), encoding="utf-8")))
    done = sorted(seed for seed, c in counts.items() if len(c) == cells and len(set(c)) == 1)
    return done, sorted(set(counts) - set(done))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="main")
    ap.add_argument("--seeds", type=int, nargs="*", default=None,
                    help="seeds to report; default: every seed that is complete for all models")
    args = ap.parse_args()
    base = os.path.join(config.RUNS_DIR, args.tag)
    use, partial = complete_seeds(base)
    if args.seeds is not None:
        use, partial = sorted(args.seeds), []
    print("seeds reported: %s%s" % (use, " | still running, left out: %s" % partial if partial else ""))
    gold = {}
    for seed in config.SEEDS:
        for r in config.read_jsonl(config.syn_path(seed)):
            gold[r["id"]] = r

    real_path = os.path.join(config.REAL_DIR, "real_labelled.jsonl")
    if os.path.exists(real_path):
        for r in config.read_jsonl(real_path):
            gold[r["id"]] = r

    summary = {"tag": args.tag, "seeds_reported": use, "seeds_left_out": partial, "models": {}}
    table, field_rows = [], []
    for slug in sorted(os.listdir(base)):
        mdir = os.path.join(base, slug)
        if not os.path.isdir(mdir):
            continue
        meta = json.load(open(os.path.join(mdir, "run_meta.json"), encoding="utf-8"))
        model = meta["model"]["model"]
        summary["models"][model] = {"meta": meta, "settings": {}}
        for s in config.all_settings():
            sdir = os.path.join(mdir, s["id"])
            if not os.path.isdir(sdir):
                continue
            arms = [("on", True)] if s["anchor"] == "on" else [("off", False)]
            if s["anchor"] == "on":
                arms.append(("quotes_only", False))
            for arm, apply_gate in arms:
                per_seed = {}
                for fn in sorted(os.listdir(sdir)):
                    seed = int(fn.split("_")[1].split(".")[0])
                    if seed not in use:
                        continue
                    per_seed[seed] = score_file(os.path.join(sdir, fn), gold, s["anchor"] == "on", apply_gate)
                agg = {}
                for k in KEYS:
                    mu, sd = mean_sd([per_seed[x].get(k) for x in per_seed])
                    agg[k] = {"mean": mu, "sd": sd}
                n_total = sum(per_seed[x]["n"] for x in per_seed)
                key = "%s|%s" % (s["id"], arm)
                summary["models"][model]["settings"][key] = {
                    "format": s["format"], "anchor_arm": arm, "temperature": s["temperature"],
                    "seeds": sorted(per_seed), "n_total": n_total, "mean": agg,
                    "per_seed": {str(k): v for k, v in per_seed.items()},
                }
                row = {"model": model, "format": s["format"], "anchor": arm, "temperature": s["temperature"],
                       "seeds": len(per_seed), "n": n_total}
                for k in KEYS:
                    row[k] = "" if agg[k]["mean"] is None else round(agg[k]["mean"], 4)
                    row[k + "_sd"] = "" if agg[k]["sd"] is None else round(agg[k]["sd"], 4)
                table.append(row)
                for f in EXTRACT_FIELDS:
                    vals = [per_seed[x]["per_field"][f] for x in per_seed]
                    field_rows.append({
                        "model": model, "format": s["format"], "anchor": arm, "temperature": s["temperature"],
                        "field": f,
                        "precision": round(statistics.mean(v["precision"] for v in vals), 4),
                        "recall": round(statistics.mean(v["recall"] for v in vals), 4),
                        "f1": round(statistics.mean(v["f1"] for v in vals), 4),
                        "emitted": sum(v.get("emitted", 0) for v in vals),
                        "correct": sum(v.get("correct", 0) for v in vals),
                        "gold_has": sum(v.get("gold_has", 0) for v in vals),
                        "dropped": sum(v.get("dropped", 0) for v in vals) if arm == "on" else "",
                    })

    os.makedirs(os.path.join(config.RESULTS_DIR, "tables"), exist_ok=True)
    with open(os.path.join(config.RESULTS_DIR, "summary_%s.json" % args.tag), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    for name, rows in (("settings", table), ("fields", field_rows)):
        if not rows:
            continue
        with open(os.path.join(config.RESULTS_DIR, "tables", "%s_%s.csv" % (args.tag, name)), "w",
                  encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    print("%-12s %-6s %-11s %4s %4s | %5s %5s %5s | %6s %6s %6s | %6s %6s | %6s" % (
        "model", "fmt", "anchor", "temp", "n", "P", "R", "F1", "halluc", "ffill", "drop", "evF1", "schF", "sec"))
    for r in table:
        def g(k):
            return "%.3f" % r[k] if r[k] != "" else "  -  "
        print("%-12s %-6s %-11s %4s %4d | %s %s %s | %6s %6s %6s | %6s %6s | %6.1f" % (
            r["model"], r["format"], r["anchor"], r["temperature"], r["n"], g("precision"), g("recall"), g("f1"),
            g("hallucination_rate"), g("false_fill_rate"), g("drop_rate") if r["anchor"] == "on" else "  -  ",
            g("event_type_macro_f1"), g("schema_failure_rate"), r["sec_per_narrative"] or 0))
    try:
        make_figures(summary, args.tag)
    except ImportError as exc:
        # tables and the summary are already written; only the plots need matplotlib
        print("figures skipped (matplotlib could not be loaded: %s)" % str(exc).splitlines()[0])


def make_figures(summary, tag):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
                         "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    out_dir = os.path.join(config.RESULTS_DIR, "figures")
    os.makedirs(out_dir, exist_ok=True)
    for model, md in summary["models"].items():
        order = [k for k in md["settings"] if not k.endswith("quotes_only")]
        if not order:
            continue
        labels = []
        for k in order:
            s = md["settings"][k]
            labels.append("%s\n%s\nT=%g" % (s["format"], "rule " + s["anchor_arm"], s["temperature"]))
        x = list(range(len(order)))

        def col(key):
            return [md["settings"][k]["mean"][key]["mean"] or 0.0 for k in order]

        fig, ax = plt.subplots(figsize=(3.45, 2.3), dpi=300)
        w = 0.27
        ax.bar([i - w for i in x], col("precision"), w, label="Precision", color="#1f3b5c")
        ax.bar(x, col("recall"), w, label="Recall", color="#7a9cc6")
        ax.bar([i + w for i in x], col("f1"), w, label="F1", color="#c9c9c9", edgecolor="#555555", linewidth=0.4)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=6)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("Field-level score")
        ax.legend(ncol=3, fontsize=6.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.16))
        fig.tight_layout()
        fig.savefig(os.path.join(out_dir, "%s_%s_prf.png" % (tag, config.model_slug(model))))
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(3.45, 2.3), dpi=300)
        ax.bar([i - w for i in x], [100 * v for v in col("hallucination_rate")], w, label="Invented date/amount", color="#8c1c13")
        ax.bar(x, [100 * v for v in col("false_fill_rate")], w, label="Unstated field filled", color="#d98880")
        ax.bar([i + w for i in x], [100 * v for v in col("drop_rate")], w, label="Dropped by rule", color="#c9c9c9",
               edgecolor="#555555", linewidth=0.4)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=6)
        ax.set_ylabel("Share of values (%)")
        ax.legend(ncol=1, fontsize=6.5, frameon=False, loc="upper right")
        fig.tight_layout()
        fig.savefig(os.path.join(out_dir, "%s_%s_risk.png" % (tag, config.model_slug(model))))
        plt.close(fig)
    print("figures written to", out_dir)


if __name__ == "__main__":
    main()
