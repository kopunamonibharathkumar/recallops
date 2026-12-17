"""
memory.py - everything that talks to Hindsight (the agent's long-term memory).

Three simple jobs:
  1. ensure_bank()    -> make sure our memory "bank" exists (like a folder for memories)
  2. save_incident()  -> store a resolved incident  (Hindsight "retain")
  3. find_similar()   -> search past incidents       (Hindsight "recall")
"""

import os

from hindsight_client import Hindsight

BANK_ID = os.getenv("HINDSIGHT_BANK_ID", "incident-memory")

BANK_MISSION = (
    "You are the long-term memory of an on-call engineering team. "
    "Remember every production incident: the service, the symptoms and error messages, "
    "the root cause, every fix that was tried, which fixes WORKED and which FAILED, "
    "and how long it took to resolve. Notice patterns such as incidents that follow deploys."
)


def get_client() -> Hindsight:
    """Create the Hindsight client from the settings in the .env file."""
    base_url = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai")
    api_key = os.getenv("HINDSIGHT_API_KEY") or None  # not needed for a local server
    return Hindsight(base_url=base_url, api_key=api_key, timeout=300)


def ensure_bank(client: Hindsight) -> None:
    """Create the memory bank. If it already exists, that's fine."""
    try:
        client.create_bank(
            bank_id=BANK_ID,
            name="Incident Memory",
            mission=BANK_MISSION,
        )
    except Exception:
        # Most likely the bank already exists. Real connection problems
        # will show up (with a clear message) on the next recall/retain.
        pass


def incident_to_text(inc: dict) -> str:
    """
    Turn an incident into plain text.

    We write ALL the important facts into the text itself (including which
    fixes failed), so Hindsight can learn from them and give them back later.
    """
    lines = [
        f"Incident {inc['id']} on {inc['date'][:10]} - service: {inc['service']} - severity: {inc['severity']}",
        f"Title: {inc['title']}",
        f"Symptoms / alert: {inc['alert']}",
        f"Root cause: {inc['root_cause']}",
    ]
    for step in inc.get("fixes_tried", []):
        result = "WORKED" if step["worked"] else "DID NOT WORK"
        lines.append(f"Fix tried: {step['action']} -> {result}")
    lines.append(f"Time to resolve: {inc['minutes_to_resolve']} minutes")
    if inc.get("lesson"):
        lines.append(f"Lesson learned: {inc['lesson']}")
    return "\n".join(lines)


def save_incident(client: Hindsight, inc: dict) -> None:
    """Store one resolved incident in Hindsight memory (retain)."""
    client.retain(
        bank_id=BANK_ID,
        content=incident_to_text(inc),
        timestamp=inc["date"],
        context="resolved production incident / post-mortem",
        document_id=inc["id"],
        metadata={"service": inc["service"], "severity": inc["severity"]},
        tags=[inc["service"]],
    )


def find_similar(client: Hindsight, alert: str, limit: int = 5) -> list[dict]:
    """
    Search memory for past incidents similar to this alert (recall).

    Returns a short list like:
      [{"incident": "INC-1042", "fact": "...", "full_text": "...", "date": "..."}]
    """
    response = client.recall(
        bank_id=BANK_ID,
        query=f"Past incidents similar to this alert, their root cause and which fixes worked or failed:\n{alert}",
        budget="mid",
        include_chunks=True,  # also give back the original incident text
    )

    chunks = response.chunks or {}
    found: dict[str, dict] = {}

    for r in response.results:
        key = r.document_id or r.id  # group facts by incident
        if key in found:
            continue
        chunk = chunks.get(r.chunk_id) if r.chunk_id else None
        found[key] = {
            "incident": r.document_id or "memory",
            "fact": r.text,
            "full_text": chunk.text if chunk else r.text,
            "date": str(r.occurred_start or r.mentioned_at or "")[:10],
        }
        if len(found) >= limit:
            break

    return list(found.values())
