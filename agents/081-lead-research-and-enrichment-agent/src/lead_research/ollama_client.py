"""Optional plain-language explainer via a local Ollama server.

Env: OLLAMA_HOST (default http://localhost:11434),
     OLLAMA_MODEL (default llama3.1:8b — open weights).
Runs only AFTER deterministic decisions are fixed and returns text
only: it cannot change a score or routing decision. The prompt carries
only lead IDs, decisions, scores, and rule titles — never contact
names, email addresses, or company details. Any failure degrades
gracefully. Stdlib urllib only — no extra dependency.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import ResearchState

PROMPT = """You are a sales-operations analyst. A deterministic rules engine
already scored and routed each lead below. Do not change any decision or
score. In at most 8 short bullet points, summarise which leads a human
should review first and what data problems block the rest.

{summary}
"""


def _summary_text(state: ResearchState) -> str:
    """IDs/decisions/scores/rule titles only — no contact details."""
    lines = []
    for r in state.ranked():
        rules = "; ".join(f"{f.rule_id} {f.title}" for f in r.findings)
        lines.append(f"- {r.lead.lead_id} "
                     f"({r.decision.value if r.decision else '?'}, "
                     f"score {r.score}): {rules or 'no findings'}")
    return "\n".join(lines) or "(no leads)"


def maybe_explain(state: ResearchState,
                  timeout: float = 60.0) -> tuple[str, str]:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
    payload = json.dumps({
        "model": model, "stream": False,
        "prompt": PROMPT.format(summary=_summary_text(state)),
    }).encode()
    req = urllib.request.Request(f"{host}/api/generate", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        return data.get("response", "").strip(), f"ok ({model} via {host})"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return "", (f"skipped — Ollama unreachable at {host} "
                    f"({e.__class__.__name__}); start it and "
                    f"`ollama pull {model}` to enable explanations")
