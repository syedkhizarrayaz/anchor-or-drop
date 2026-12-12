"""Study configuration: seeds, data size, models and the 2 x 2 x 2 settings grid."""
import itertools
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
SYN_DIR = os.path.join(DATA_DIR, "synthetic")
REAL_DIR = os.path.join(DATA_DIR, "real")
RESULTS_DIR = os.path.join(ROOT, "results")
RUNS_DIR = os.path.join(RESULTS_DIR, "runs")

# Reproducibility: every random draw in the study comes from one of these seeds.
SEEDS = [42, 7, 2026]
N_PER_SEED = 600            # 3 x 600 = 1,800 narratives in total
EVAL_PER_TYPE = 8           # held-out narratives per event type per seed for the model runs

MODELS = ["qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b", "gemma3:4b"]

FORMATS = ["free", "schema"]       # free-form JSON vs schema-constrained output
ANCHORS = ["off", "on"]            # anchor-or-drop
TEMPERATURES = [0.0, 0.7]

NUM_PREDICT = 400
NUM_CTX = 2048


def setting_id(fmt, anchor, temp):
    return "fmt-%s_anc-%s_t-%s" % (fmt, anchor, ("%g" % temp))


def all_settings():
    out = []
    for fmt, anchor, temp in itertools.product(FORMATS, ANCHORS, TEMPERATURES):
        out.append({"id": setting_id(fmt, anchor, temp), "format": fmt, "anchor": anchor, "temperature": temp})
    return out


def model_slug(model):
    return model.replace(":", "_").replace("/", "_")


def syn_path(seed):
    return os.path.join(SYN_DIR, "seed_%d.jsonl" % seed)


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
