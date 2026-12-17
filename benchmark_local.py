"""
benchmark_local.py - which local model works best on an office laptop?

Runs the same 3 alerts (with the same memories) through several Ollama models
and measures speed and whether each answer used the memory correctly.

  python benchmark_local.py                 # processor only (like an office laptop)
  python benchmark_local.py --gpu           # use the graphics card if there is one
  python benchmark_local.py --models qwen3.5:4b,gemma4:e2b
"""

import argparse
import json
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import agent  # noqa: E402
import memory  # noqa: E402

OLLAMA = "http://localhost:11434"
CACHE = HERE / "logs" / "benchmark_memories.json"

ALERTS = {
    "payment": (
        "[PagerDuty] SEV-1 payment-service: HTTP 5xx rate 38% (threshold 2%)\n"
        "ERROR ChargeController - HikariPool-1 - Connection is not available, request timed out after 30000ms.\n"
        "Deploy payment-service v4.19.0 finished 40 minutes ago."
    ),
    "checkout": (
        "[Grafana] checkout-api p95 latency 4.8s (normal 300ms)\n"
        "redis.exceptions.ResponseError: OOM command not allowed when used memory > 'maxmemory'."
    ),
    "auth": (
        "[Datadog] auth-service: 401 responses up 900% in 10 minutes\n"
        "WARN JwtValidator - JWT signature verification failed: kid 'k-2026-12' not found in JWKS"
    ),
}

# What a correct, memory-based answer should mention (any word in a group counts).
CHECKS = {
    "payment": [["INC-1076", "INC-1058", "INC-1031"], ["roll back", "rollback", "roll-back"], ["restart"]],
    "checkout": [["INC-1039", "INC-1069"], ["TTL", "allkeys-lru", "maxmemory-policy"], ["FLUSHALL", "flush"]],
    "auth": [["INC-1047"], ["JWKS"], ["restart", "refresh"]],
}


def get_memories() -> dict:
    """Fetch memories once and reuse them, so every model gets exactly the same input."""
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    client = memory.get_client()
    mems = {k: memory.find_similar(client, a) for k, a in ALERTS.items()}
    client.close()
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(mems, indent=2), encoding="utf-8")
    return mems


def build_messages(alert: str, mems: list[dict], short: bool) -> list[dict]:
    if short:  # memory-first: only the key facts, much less to read
        past = "\n".join(f"- {m['incident']} ({m['date']}): {m['fact']}" for m in mems)
    else:
        past = "\n\n---\n\n".join(m["full_text"] for m in mems)
    return [
        {"role": "system", "content": agent.SYSTEM_PROMPT + agent.MEMORY_RULES},
        {"role": "user", "content": f"PAST INCIDENTS FROM MEMORY:\n{past}\n\n=====\n\nALERT:\n{alert}"},
    ]


def chat(model: str, messages: list[dict], gpu: bool) -> dict:
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"temperature": 0.3, "num_ctx": 8192, "num_predict": 600},
    }
    if not gpu:
        payload["options"]["num_gpu"] = 0  # processor only, like an office laptop
    r = httpx.post(f"{OLLAMA}/api/chat", json=payload, timeout=900)
    if r.status_code == 400 and "think" in r.text:  # model without a thinking mode
        payload.pop("think")
        r = httpx.post(f"{OLLAMA}/api/chat", json=payload, timeout=900)
    r.raise_for_status()
    return r.json()


def score(name: str, text: str) -> tuple[int, int]:
    low = text.lower()
    hits = sum(any(w.lower() in low for w in group) for group in CHECKS[name])
    return hits, len(CHECKS[name])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="qwen3.5:4b,gemma4:e2b,phi4-mini:3.8b")
    ap.add_argument("--gpu", action="store_true")
    ap.add_argument("--short", action="store_true", help="memory-first short prompt")
    ap.add_argument("--out", default=str(HERE / "logs" / "benchmark_results.json"))
    args = ap.parse_args()

    mems = get_memories()
    mode = ("GPU" if args.gpu else "CPU only") + (" + short prompt" if args.short else "")
    results = []

    for model in args.models.split(","):
        print(f"\n=== {model} ({mode}) ===")
        t = time.time()
        chat(model, [{"role": "user", "content": "Say OK."}], args.gpu)  # load the model first
        print(f"  loaded in {time.time() - t:.1f}s")
        for name, alert in ALERTS.items():
            r = chat(model, build_messages(alert, mems[name], args.short), args.gpu)
            text = agent._clean(r["message"]["content"])
            hits, total = score(name, text)
            row = {
                "model": model, "mode": mode, "alert": name,
                "seconds": round(r["total_duration"] / 1e9, 1),
                "read_seconds": round(r.get("prompt_eval_duration", 0) / 1e9, 1),
                "prompt_tokens": r.get("prompt_eval_count", 0),
                "write_tokens_per_s": round(r["eval_count"] / (r["eval_duration"] / 1e9), 1),
                "score": f"{hits}/{total}",
                "answer": text,
            }
            results.append(row)
            print(f"  {name:9s} {row['seconds']:6.1f}s total | reading {row['read_seconds']}s "
                  f"({row['prompt_tokens']} tokens) | writing {row['write_tokens_per_s']} tok/s | memory check {row['score']}")
        httpx.post(f"{OLLAMA}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)  # free RAM

    Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved to {args.out}")


if __name__ == "__main__":
    main()
