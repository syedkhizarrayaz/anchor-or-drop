"""Supervised baseline for event-type classification: TF-IDF features with a
linear SVM and a multinomial naive Bayes classifier, as in Pakhchanyan et al.

    python scripts/run_baseline.py

Two evaluations per seed:
  heldout  train on the training scenarios, test on scenarios never seen in training
  cv5      stratified 5-fold cross-validation over all narratives of the seed
           (scenarios are shared between folds, so this is the easy case)

Output: results/baseline.json
"""
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from aod import config
from aod.generator import eval_subset
from aod.taxonomy import EVENT_TYPES


def models(seed):
    def vec():
        return TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    return {
        "tfidf_svm": make_pipeline(vec(), LinearSVC(C=1.0, random_state=seed)),
        "tfidf_nb": make_pipeline(vec(), MultinomialNB(alpha=1.0)),
    }


def score(y, p):
    return {"accuracy": accuracy_score(y, p),
            "macro_f1": f1_score(y, p, labels=EVENT_TYPES, average="macro", zero_division=0)}


def main():
    out = {"seeds": config.SEEDS, "per_seed": {}, "summary": {}}
    for seed in config.SEEDS:
        rows = config.read_jsonl(config.syn_path(seed))
        X = [r["text"] for r in rows]
        y = [r["gold"]["event_type"] for r in rows]
        tr = [i for i, r in enumerate(rows) if r["split"] == "train"]
        te = [i for i, r in enumerate(rows) if r["split"] == "test"]
        sub_ids = {r["id"] for r in eval_subset(rows, config.EVAL_PER_TYPE, seed)}
        sub = [i for i, r in enumerate(rows) if r["id"] in sub_ids]
        res = {}
        for name, clf in models(seed).items():
            clf.fit([X[i] for i in tr], [y[i] for i in tr])
            res[name] = {
                "heldout": score([y[i] for i in te], clf.predict([X[i] for i in te])),
                "heldout_eval_subset": score([y[i] for i in sub], clf.predict([X[i] for i in sub])),
            }
            skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
            folds = []
            for a, b in skf.split(X, y):
                m = models(seed)[name]
                m.fit([X[i] for i in a], [y[i] for i in a])
                folds.append(score([y[i] for i in b], m.predict([X[i] for i in b])))
            res[name]["cv5"] = {k: statistics.mean(f[k] for f in folds) for k in ("accuracy", "macro_f1")}
        out["per_seed"][str(seed)] = {"n_train": len(tr), "n_test": len(te), "n_eval_subset": len(sub), **res}
        print("seed", seed, json.dumps({k: {e: round(v["macro_f1"], 4) for e, v in r.items()} for k, r in res.items()}))
    for name in ("tfidf_svm", "tfidf_nb"):
        out["summary"][name] = {}
        for ev in ("heldout", "heldout_eval_subset", "cv5"):
            for metric in ("accuracy", "macro_f1"):
                vals = [out["per_seed"][str(s)][name][ev][metric] for s in config.SEEDS]
                out["summary"][name]["%s_%s" % (ev, metric)] = {
                    "mean": statistics.mean(vals), "sd": statistics.stdev(vals), "values": vals}
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    with open(os.path.join(config.RESULTS_DIR, "baseline.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("\nmean macro-F1 over seeds")
    for name, s in out["summary"].items():
        print("  %-10s heldout %.4f (sd %.4f)   cv5 %.4f (sd %.4f)" % (
            name, s["heldout_macro_f1"]["mean"], s["heldout_macro_f1"]["sd"],
            s["cv5_macro_f1"]["mean"], s["cv5_macro_f1"]["sd"]))


if __name__ == "__main__":
    main()
