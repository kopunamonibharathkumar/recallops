"""
agent.py - the "brain". Sends the alert (and any memories) to the AI model on Groq.

We use a plain chat request (no function calling), so there are no
tool-call errors to worry about.
"""

import os
import re

from groq import Groq

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

SYSTEM_PROMPT = (
    "You are IncidentMind, an on-call assistant for a production engineering team. "
    "An alert has just fired. Give the engineer a short, practical response:\n"
    "1. Most likely cause (one or two lines)\n"
    "2. Numbered steps to fix it, most likely to work first\n"
    "3. What NOT to do (only if you know a fix failed before)\n"
    "Keep it under 180 words. Use simple markdown."
)

MEMORY_RULES = (
    "\n\nYou have the team's memory of past incidents below. Use it:\n"
    "- If a past incident matches, say so and name it (e.g. 'This matches INC-1042 from 2026-11-20').\n"
    "- Recommend the fix that WORKED before, and say how long it took.\n"
    "- Warn against fixes that DID NOT WORK before.\n"
    "- Point out patterns (for example: it keeps happening after Friday deploys).\n"
    "- If nothing in memory matches, say that clearly and give general advice."
)


def _clean(text: str) -> str:
    """Some models (e.g. qwen) put their private thinking in <think> tags. Remove it."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def answer(alert: str, memories: list[dict] | None) -> str:
    """
    Ask the AI for help with an alert.
      memories=None  -> agent WITHOUT memory (generic advice)
      memories=[...] -> agent WITH memory (uses past incidents)
    """
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    system = SYSTEM_PROMPT
    user = f"ALERT:\n{alert}"

    if memories is not None:
        system += MEMORY_RULES
        if memories:
            past = "\n\n---\n\n".join(m["full_text"] for m in memories)
        else:
            past = "(no similar past incidents found)"
        user = f"PAST INCIDENTS FROM MEMORY:\n{past}\n\n=====\n\n{user}"

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.3,
    )
    return _clean(response.choices[0].message.content or "")
