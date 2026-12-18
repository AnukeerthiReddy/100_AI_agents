"""Optional local Ollama narrator (phi4-mini). Text only, post-decision.

Receives only item IDs, kinds, statuses, and rule IDs — never transcript
text — and its output can never change an extraction, status, or score.
Skips gracefully when no Ollama server is running.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from .models import MeetingResult

DEFAULT_MODEL = "phi4-mini"
DEFAULT_HOST = "http://localhost:11434"


def narrator_prompt(results: list[MeetingResult]) -> str:
    facts = []
    for r in results:
        facts.append({
            "meeting": r.meeting_id, "readiness": r.readiness_score,
            "band": r.readiness_band,
            "items": [{"id": i.item_id, "kind": i.kind, "status": i.status,
                       "rules": i.rule_ids} for i in r.items],
        })
    return ("Summarise these meeting-extraction results in 3-4 plain sentences "
            "for the meeting organiser. Do not invent owners, dates, or tasks.\n"
            + json.dumps(facts))


def narrate(results: list[MeetingResult], model: str = DEFAULT_MODEL,
            host: str = DEFAULT_HOST, timeout: float = 30.0) -> str:
    payload = json.dumps({"model": model, "prompt": narrator_prompt(results),
                          "stream": False}).encode()
    req = urllib.request.Request(
        f"{host.rstrip('/')}/api/generate", data=payload,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read()).get("response", "").strip() \
                or "[narrator returned no text]"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return f"[narrator skipped: Ollama not reachable at {host} ({exc.__class__.__name__})]"
