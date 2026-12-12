"""Thin client for a local Ollama server (standard library only)."""
import json
import time
import urllib.error
import urllib.request

HOST = "http://localhost:11434"


def _post(path, payload, timeout):
    req = urllib.request.Request(
        HOST + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get(path, timeout=30):
    with urllib.request.urlopen(HOST + path, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def server_version():
    return _get("/api/version").get("version")


def model_info(model):
    """Digest, size and quantisation of an installed model, for the run log."""
    info = {"model": model}
    for m in _get("/api/tags").get("models", []):
        if m.get("name") == model or m.get("model") == model:
            info["digest"] = m.get("digest")
            info["size_bytes"] = m.get("size")
            d = m.get("details", {})
            info["parameter_size"] = d.get("parameter_size")
            info["quantization"] = d.get("quantization_level")
            info["family"] = d.get("family")
            break
    return info


def chat(model, system, user, fmt=None, temperature=0.0, seed=0,
         num_predict=400, num_ctx=2048, timeout=900):
    """One chat completion. fmt is None (free-form) or a JSON schema dict."""
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": temperature, "seed": seed,
                    "num_predict": num_predict, "num_ctx": num_ctx},
    }
    if fmt is not None:
        payload["format"] = fmt
    t0 = time.perf_counter()
    try:
        out = _post("/api/chat", payload, timeout)
        err = None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        out, err = {}, repr(exc)
    wall = time.perf_counter() - t0
    return {
        "content": (out.get("message") or {}).get("content", ""),
        "error": err,
        "wall_s": round(wall, 3),
        "done_reason": out.get("done_reason"),
        "prompt_tokens": out.get("prompt_eval_count"),
        "output_tokens": out.get("eval_count"),
        "eval_s": round(out.get("eval_duration", 0) / 1e9, 3) if out else None,
        "load_s": round(out.get("load_duration", 0) / 1e9, 3) if out else None,
    }
