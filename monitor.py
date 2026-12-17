"""
monitor.py - shared code for the always-on Live monitor.

  - reads new lines from the system log file
  - finds error lines and groups them (so 100 errors = 1 popup, not 100)
  - asks memory + AI for the fix
  - saves each detection so the app's Live monitor page can show it
  - can write fake outages into the log (for the demo)
"""

import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import agent
import memory

LOG_DIR = Path(__file__).with_name("logs")
LOG_FILE = LOG_DIR / "system.log"
DETECTIONS_FILE = LOG_DIR / "detections.json"
HEARTBEAT_FILE = LOG_DIR / "watcher_heartbeat.txt"

COOLDOWN_SECONDS = 300  # the same problem won't pop up again for 5 minutes

# Log line format:  2026-12-17T02:14:07Z ERROR payment-service ChargeController - message
LINE_RE = re.compile(r"^(\S+)\s+(DEBUG|INFO|WARN|ERROR|FATAL)\s+(\S+)\s+(.*)$")


# ---------- reading the log ----------

def ensure_files() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    LOG_FILE.touch(exist_ok=True)


def end_of_log() -> int:
    ensure_files()
    return LOG_FILE.stat().st_size


def read_new_lines(offset: int) -> tuple[list[str], int]:
    """Return the lines added to the log since `offset`, and the new offset."""
    ensure_files()
    size = LOG_FILE.stat().st_size
    if size < offset:  # log was cleared -> start again from the top
        offset = 0
    with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
        f.seek(offset)
        data = f.read()
        offset = f.tell()
    return [ln for ln in data.splitlines() if ln.strip()], offset


def parse(line: str) -> dict | None:
    m = LINE_RE.match(line)
    if not m:
        return None
    return {"time": m[1], "level": m[2], "service": m[3], "message": m[4], "raw": line}


def fingerprint(service: str, message: str) -> str:
    """Same kind of error -> same fingerprint (numbers and ids removed)."""
    text = re.sub(r"[0-9a-f]{6,}|\d+", "#", message.lower())
    return f"{service}|{text[:80]}"


def group_errors(lines: list[str]) -> list[dict]:
    """
    Turn a batch of new log lines into problem groups, one per broken service.
    Each group keeps that service's error lines plus useful context such as
    a recent deploy message.
    """
    parsed = [p for p in (parse(ln) for ln in lines) if p]
    groups: dict[str, dict] = {}
    for p in parsed:
        if p["level"] in ("ERROR", "FATAL"):
            g = groups.setdefault(p["service"], {"service": p["service"], "lines": [], "count": 0})
            g["count"] += 1
            if len(g["lines"]) < 6:
                g["lines"].append(p["raw"])
    for g in groups.values():
        # recent changes (deploys, key rotations...) are often the cause, so include them
        context = [p["raw"] for p in parsed
                   if p["level"] in ("INFO", "WARN")
                   and re.search(r"deploy|rotat|release|config", p["message"], re.I)]
        first_error = parse(g["lines"][0])
        g["fingerprint"] = fingerprint(g["service"], first_error["message"])
        g["alert"] = "\n".join(context[-2:] + g["lines"]) + f"\n({g['count']} error lines in the last few seconds)"
    return list(groups.values())


# ---------- detections (shared with the app) ----------

def load_detections() -> list[dict]:
    try:
        return json.loads(DETECTIONS_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, PermissionError):
        return []


def save_detections(items: list[dict]) -> None:
    ensure_files()
    tmp = DETECTIONS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[-50:], indent=2), encoding="utf-8")
    for _ in range(5):
        try:
            os.replace(tmp, DETECTIONS_FILE)
            return
        except PermissionError:  # the app is reading it right now, try again
            time.sleep(0.2)


def is_duplicate(group: dict, detections: list[dict]) -> dict | None:
    """Return the recent detection for the same problem, if there is one."""
    now = time.time()
    for d in reversed(detections):
        if d["fingerprint"] == group["fingerprint"] and now - d["epoch"] < COOLDOWN_SECONDS:
            return d
    return None


def diagnose(group: dict, client) -> dict:
    """Ask memory + AI about one problem group. Never crashes: errors go into the result."""
    try:
        memories = memory.find_similar(client, group["alert"])
    except Exception as e:
        memories = []
        group["memory_error"] = str(e)
    try:
        answer = agent.answer(group["alert"], memories)
    except Exception as e:
        answer = f"AI model could not answer: {e}"
    return {
        "id": uuid.uuid4().hex[:8],
        "epoch": time.time(),
        "time": datetime.now().strftime("%H:%M:%S"),
        "service": group["service"],
        "fingerprint": group["fingerprint"],
        "alert": group["alert"],
        "error_lines": group["count"],
        "repeats": 0,
        "answer": answer,
        "incidents": [m["incident"] for m in memories if m["incident"] != "memory"],
        "memory_error": group.get("memory_error"),
    }


# ---------- fake outages for the demo ----------

def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


SCENARIOS = {
    "💳 Payments failing": [
        ("INFO", "payment-service", "DeployController - Deploy payment-service v4.19.0 finished (rolled out to 6/6 pods)"),
        ("INFO", "payment-service", "ChargeController - POST /v1/charges 200 112ms"),
        *[("ERROR", "payment-service",
           "ChargeController - HikariPool-1 - Connection is not available, request timed out after 30000ms.")] * 6,
        ("ERROR", "payment-service", "ApiGateway - upstream payment-service returned 503 for POST /v1/charges"),
    ],
    "🛒 Checkout slow": [
        ("WARN", "checkout-api", "CartController - GET /cart p95 latency 4.8s"),
        *[("ERROR", "checkout-api",
           "redis.exceptions.ResponseError: OOM command not allowed when used memory > 'maxmemory'.")] * 5,
    ],
    "🔑 Users logged out": [
        ("INFO", "auth-service", "KeyManager - Signing key rotated, new kid 'k-2026-12'"),
        *[("ERROR", "api-gateway",
           "JwtValidator - JWT signature verification failed: kid 'k-2026-12' not found in JWKS")] * 5,
    ],
    "🧾 Invoices failing": [
        *[("ERROR", "invoice-service",
           "InvoiceUploader - S3 PutObject failed: AccessDenied (bucket invoices-prod policy denies s3:PutObject)")] * 3,
    ],
}


def simulate(name: str) -> None:
    """Write a fake outage into the log, as if the real system produced it."""
    ensure_files()
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        for level, service, msg in SCENARIOS[name]:
            f.write(f"{_now()} {level} {service} {msg}\n")


def write_healthy_lines(n: int = 3) -> None:
    """Normal 'everything is fine' traffic, so the log looks alive."""
    ensure_files()
    samples = [
        ("INFO", "checkout-api", "CartController - GET /cart 200 84ms"),
        ("INFO", "payment-service", "ChargeController - POST /v1/charges 200 131ms"),
        ("INFO", "search-service", "SearchController - GET /search?q=shoes 200 42ms"),
        ("INFO", "order-worker", "OrderConsumer - processed order batch size=25 lag=0"),
    ]
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        for level, service, msg in samples[:n]:
            f.write(f"{_now()} {level} {service} {msg}\n")


def watcher_running() -> bool:
    try:
        return time.time() - HEARTBEAT_FILE.stat().st_mtime < 10
    except FileNotFoundError:
        return False
