"""Run one local model over the evaluation subset for the chosen settings.

    python scripts/run_llm.py --model qwen2.5:3b
    python scripts/run_llm.py --model qwen2.5:3b --seeds 42 --per-type 3 --tag pilot

Only raw replies and timings are stored (results/runs/<tag>/<model>/<setting>/seed_<seed>.jsonl).
Scoring is done afterwards by scripts/summarise.py, so results can be re-scored
without calling the model again. The run can be stopped and restarted: finished
narratives are skipped.
"""
import argparse
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aod import config, llm
from aod.generator import eval_subset
from aod.prompts import json_schema, prompt_hash, system_prompt, user_prompt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--seeds", type=int, nargs="*", default=config.SEEDS)
    ap.add_argument("--per-type", type=int, default=config.EVAL_PER_TYPE)
    ap.add_argument("--settings", nargs="*", default=None, help="setting ids; default all eight")
    ap.add_argument("--tag", default=None, help="sub-folder under results/runs (default: main, or real)")
    ap.add_argument("--dataset", choices=["synthetic", "real"], default="synthetic",
                    help="real = the hand-labelled regulator notices in data/real/real_labelled.jsonl")
    args = ap.parse_args()

    if args.tag is None:
        args.tag = "main" if args.dataset == "synthetic" else "real"
    real = None
    if args.dataset == "real":
        real = config.read_jsonl(os.path.join(config.REAL_DIR, "real_labelled.jsonl"))
    settings = [s for s in config.all_settings() if args.settings is None or s["id"] in args.settings]
    base = os.path.join(config.RUNS_DIR, args.tag, config.model_slug(args.model))
    os.makedirs(base, exist_ok=True)
    meta = {
        "model": llm.model_info(args.model),
        "ollama_version": llm.server_version(),
        "dataset": args.dataset, "seeds": args.seeds, "per_type": args.per_type,
        "num_predict": config.NUM_PREDICT, "num_ctx": config.NUM_CTX,
        "settings": [dict(s, prompt_hash=prompt_hash(s["anchor"] == "on", s["format"] == "schema")) for s in settings],
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    # keep earlier invocations (for example the pilot) in the history of the same run folder
    meta_path = os.path.join(base, "run_meta.json")
    history = []
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as fh:
            old = json.load(fh)
        history = old.pop("history", []) + [old]
    meta["history"] = history
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)

    t_start = time.time()
    calls = failed = streak = 0
    # A call that fails (server down, timeout after the laptop slept) is not stored,
    # so it is tried again: up to three passes over whatever is still missing.
    for attempt in range(3):
        missing = 0
        for seed in args.seeds:
            if real is not None:
                subset = real          # every labelled notice; the seed only sets the sampling seed
            else:
                subset = eval_subset(config.read_jsonl(config.syn_path(seed)), args.per_type, seed)
            for s in settings:
                anchor = s["anchor"] == "on"
                fmt = json_schema(anchor) if s["format"] == "schema" else None
                sysmsg = system_prompt(anchor)
                path = os.path.join(base, s["id"], "seed_%d.jsonl" % seed)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                done = set()
                if os.path.exists(path):
                    done = {r["id"] for r in config.read_jsonl(path)}
                with open(path, "a", encoding="utf-8", newline="\n") as fh:
                    for rec in subset:
                        if rec["id"] in done:
                            continue
                        reply = llm.chat(args.model, sysmsg, user_prompt(rec["text"]), fmt=fmt,
                                         temperature=s["temperature"], seed=seed,
                                         num_predict=config.NUM_PREDICT, num_ctx=config.NUM_CTX)
                        if reply["error"]:
                            failed += 1
                            streak += 1
                            missing += 1
                            print("[%s] seed=%d %s %s FAILED %s" % (
                                time.strftime("%H:%M:%S"), seed, s["id"], rec["id"], reply["error"]), flush=True)
                            if streak >= 5:
                                print("stopping: five calls in a row failed; is Ollama running?", flush=True)
                                sys.exit(1)
                            continue
                        streak = 0
                        row = {"id": rec["id"], "model": args.model, "setting": s["id"], "seed": seed,
                               "prompt_hash": prompt_hash(anchor, s["format"] == "schema"), "reply": reply}
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                        fh.flush()
                        calls += 1
                        print("[%s] seed=%d %s %s %.1fs out=%s" % (
                            time.strftime("%H:%M:%S"), seed, s["id"], rec["id"], reply["wall_s"],
                            reply["output_tokens"]), flush=True)
        if not missing:
            break
    print("done: %d calls stored, %d failed attempts, %.1f min" % (calls, failed, (time.time() - t_start) / 60), flush=True)


if __name__ == "__main__":
    main()
