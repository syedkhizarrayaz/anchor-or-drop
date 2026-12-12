"""Rewrite the results section of README.md from the scored result files.

    python scripts/update_readme.py

Only the text between the two markers in README.md is replaced. Run it after
scripts/summarise.py. Every number comes from results/baseline.json,
results/summary_main.json and, if present, results/summary_real.json.
"""
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aod import config

START, END = "<!-- results:start -->", "<!-- results:end -->"
ORDER = [("qwen2.5:3b", "Qwen2.5 3B"), ("gemma3:4b", "Gemma 3 4B"), ("qwen2.5:7b", "Qwen2.5 7B"),
         ("llama3.1:8b", "Llama 3.1 8B")]
GRID = [(f, a, t) for f in ("free", "schema") for a in ("off", "on") for t in (0.0, 0.7)]


def key(fmt, anc, t, arm=None):
    return "fmt-%s_anc-%s_t-%g|%s" % (fmt, anc, t, arm or anc)


def complete(settings, required):
    if not all(key(*r) in settings for r in required):
        return False
    sizes = {tuple(sorted((s, p["n"]) for s, p in settings[key(*r)]["per_seed"].items())) for r in required}
    return len(sizes) == 1


def val(settings, fmt, anc, t, metric, arm=None):
    return settings[key(fmt, anc, t, arm)]["mean"][metric]["mean"]


def counts(settings, fmt, name):
    total = 0
    for t in (0.0, 0.7):
        ps = settings[key(fmt, "on", t)]["per_seed"]
        total += sum(ps[s].get(name, 0) for s in ps)
    return total


def pct(x):
    return "%.1f%%" % (100 * x)


def section():
    base = json.load(open(os.path.join(config.RESULTS_DIR, "baseline.json"), encoding="utf-8"))["summary"]
    summ = json.load(open(os.path.join(config.RESULTS_DIR, "summary_main.json"), encoding="utf-8"))["models"]
    done = [(m, n) for m, n in ORDER if m in summ and complete(summ[m]["settings"], GRID)]
    partial = [n for m, n in ORDER if m in summ and (m, n) not in done]
    out = []
    if not done:
        return "No model has finished all eight settings yet.\n"
    seeds = sorted(set.intersection(*[set(summ[m]["settings"][key("schema", "on", 0.0)]["seeds"]) for m, _ in done]),
                   key=config.SEEDS.index)
    n = min(summ[m]["settings"][key("schema", "on", 0.0)]["n_total"] for m, _ in done)
    out.append("Models with all eight settings finished: %s. Seeds run: %s. Held-out narratives per setting: %d."
               % (", ".join(nm for _, nm in done), ", ".join(str(s) for s in seeds), n))
    if partial:
        out.append("Still running: %s." % ", ".join(partial))
    out.append("")
    out.append("**Field extraction, schema-constrained output, temperature 0**")
    out.append("")
    out.append("| Model | Rule | Precision | Recall | F1 | Invented | Unstated filled | Dropped |")
    out.append("|---|---|---|---|---|---|---|---|")
    for m, name in done:
        s = summ[m]["settings"]
        for lab, anc, arm in (("off", "off", None), ("quotes only", "on", "quotes_only"), ("on", "on", None)):
            out.append("| %s | %s | %.2f | %.2f | %.2f | %s | %s | %s |" % (
                name, lab, val(s, "schema", anc, 0.0, "precision", arm), val(s, "schema", anc, 0.0, "recall", arm),
                val(s, "schema", anc, 0.0, "f1", arm), pct(val(s, "schema", anc, 0.0, "hallucination_rate", arm)),
                pct(val(s, "schema", anc, 0.0, "false_fill_rate", arm)),
                pct(val(s, "schema", anc, 0.0, "drop_rate", arm)) if lab == "on" else ""))
    out.append("")
    out.append("Rule: off = plain values; quotes only = quotes requested, rule not applied; on = rule applied. "
               "Invented = dates and amounts not written anywhere in the narrative, share of those emitted. "
               "Unstated filled = share of fields the narrative does not state that received a value.")
    out.append("")
    out.append("**What the rule drops, by output format (both temperatures)**")
    out.append("")
    out.append("| Model | Dropped, free-form | Dropped, schema | Dropped values that were correct, schema | "
               "Schema failures, free-form, rule off |")
    out.append("|---|---|---|---|---|")
    for m, name in done:
        s = summ[m]["settings"]
        d_free = counts(s, "free", "dropped") / max(counts(s, "free", "proposed"), 1)
        d_sch = counts(s, "schema", "dropped") / max(counts(s, "schema", "proposed"), 1)
        right = counts(s, "schema", "dropped_correct") / max(counts(s, "schema", "dropped"), 1)
        fail = statistics.mean(val(s, "free", "off", t, "schema_failure_rate") for t in (0.0, 0.7))
        out.append("| %s | %s | %s | %s | %s |" % (name, pct(d_free), pct(d_sch), pct(right), pct(fail)))
    out.append("")
    out.append("**Event type (macro-F1 on held-out scenarios) and time per narrative**")
    out.append("")
    out.append("| System | Macro-F1, rule off | Macro-F1, rule on | Median seconds, rule off | Median seconds, rule on |")
    out.append("|---|---|---|---|---|")
    for clf, name in (("tfidf_svm", "TF-IDF + linear SVM"), ("tfidf_nb", "TF-IDF + naive Bayes")):
        out.append("| %s | %.2f | | | |" % (name, base[clf]["heldout_eval_subset_macro_f1"]["mean"]))
    for m, name in done:
        s = summ[m]["settings"]
        f_off = statistics.mean(val(s, f, "off", t, "event_type_macro_f1") for f in ("free", "schema") for t in (0.0, 0.7))
        f_on = statistics.mean(val(s, f, "on", t, "event_type_macro_f1") for f in ("free", "schema") for t in (0.0, 0.7))
        t_off = statistics.mean(val(s, "schema", "off", t, "sec_per_narrative") for t in (0.0, 0.7))
        t_on = statistics.mean(val(s, "schema", "on", t, "sec_per_narrative") for t in (0.0, 0.7))
        out.append("| %s | %.2f | %.2f | %.0f | %.0f |" % (name, f_off, f_on, t_off, t_on))
    out.append("")
    out.append("Macro-F1 of the models is the mean of the four format and temperature settings. Seconds are for "
               "schema-constrained output on a laptop CPU.")
    out.append("")
    out.append("**Baseline, event-type macro-F1, mean over three seeds**")
    out.append("")
    out.append("| Classifier | Shared scenarios (5-fold CV) | Held-out scenarios |")
    out.append("|---|---|---|")
    for clf, name in (("tfidf_svm", "TF-IDF + linear SVM"), ("tfidf_nb", "TF-IDF + naive Bayes")):
        out.append("| %s | %.3f | %.3f |" % (name, base[clf]["cv5_macro_f1"]["mean"], base[clf]["heldout_macro_f1"]["mean"]))
    out.append("")

    real_path = os.path.join(config.RESULTS_DIR, "summary_real.json")
    if os.path.exists(real_path):
        real = json.load(open(real_path, encoding="utf-8"))["models"]
        need = [("schema", "off", 0.0), ("schema", "on", 0.0)]
        rdone = [(m, nm) for m, nm in ORDER if m in real and complete(real[m]["settings"], need)]
        if rdone:
            out.append("**Real regulator notices, schema-constrained output, temperature 0**")
            out.append("")
            out.append("| Model | Rule | Notices | Precision | Recall | F1 | Unstated filled | Dropped | Event-type accuracy |")
            out.append("|---|---|---|---|---|---|---|---|---|")
            for m, name in rdone:
                s = real[m]["settings"]
                for anc in ("off", "on"):
                    out.append("| %s | %s | %d | %.2f | %.2f | %.2f | %s | %s | %.2f |" % (
                        name, anc, s[key("schema", anc, 0.0)]["n_total"], val(s, "schema", anc, 0.0, "precision"),
                        val(s, "schema", anc, 0.0, "recall"), val(s, "schema", anc, 0.0, "f1"),
                        pct(val(s, "schema", anc, 0.0, "false_fill_rate")),
                        pct(val(s, "schema", anc, 0.0, "drop_rate")) if anc == "on" else "",
                        val(s, "schema", anc, 0.0, "event_type_accuracy")))
            out.append("")
    out.append("Per-setting tables are in `results/tables/`, raw replies in `results/runs/`.")
    return "\n".join(out) + "\n"


def main():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")
    text = open(path, encoding="utf-8").read()
    i, j = text.index(START), text.index(END)
    text = text[:i + len(START)] + "\n" + section() + text[j:]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("README results section updated")


if __name__ == "__main__":
    main()
