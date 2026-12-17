"""Optional plain-language explainer via a local Ollama server.

Env: OLLAMA_HOST (default http://localhost:11434),
     OLLAMA_MODEL (default mistral:7b — open weights).
Runs only AFTER deterministic decisions are fixed and returns text
only: it cannot change a score, band, or decision. The prompt carries
only ticket IDs, decisions, bands, scores, and rule titles — never
tenant names, contact details, unit access notes, or descriptions.
Any failure degrades gracefully. Stdlib urllib only.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import TriageState

PROMPT = """You are a property-operations analyst. A deterministic
rules engine already triaged each maintenance ticket below. Do not
change any decision, band, or score. In at most 8 short bullet
points, summarise what a human coordinator should do first and what
is blocked waiting on information.

{summary}
"""


def _summary_text(state: TriageState) -> str:
    """IDs/decisions/bands/scores/rule titles only — no tenant data."""
    lines = []
    for r in state.ranked():
        rules = "; ".join(f"{f.rule_id} {f.title}"
                          for f in r.findings)
        lines.append(f"- {r.ticket.ticket_id} "
                     f"({r.decision.value if r.decision else '?'}, "
                     f"{r.band}, score {r.score:g}): "
                     f"{rules or 'no findings'}")
    return "\n".join(lines) or "(no tickets)"


def maybe_explain(state: TriageState,
                  timeout: float = 60.0) -> tuple[str, str]:
    host = os.environ.get("OLLAMA_HOST",
                          "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "mistral:7b")
    payload = json.dumps({
        "model": model, "stream": False,
        "prompt": PROMPT.format(summary=_summary_text(state)),
    }).encode()
    req = urllib.request.Request(f"{host}/api/generate", data=payload,
                                 headers={
                                     "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        return data.get("response", "").strip(), f"ok ({model} via {host})"
    except (urllib.error.URLError, TimeoutError, OSError,
            ValueError) as e:
        return "", (f"skipped — Ollama unreachable at {host} "
                    f"({e.__class__.__name__}); start it and "
                    f"`ollama pull {model}` to enable explanations")
