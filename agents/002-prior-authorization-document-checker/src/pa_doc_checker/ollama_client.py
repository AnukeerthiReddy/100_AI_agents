"""Optional plain-language explainer via a local Ollama server.

Env: OLLAMA_HOST (default http://localhost:11434),
     OLLAMA_MODEL (default qwen2.5:7b — open weights).
Runs only AFTER deterministic decisions are fixed and returns text only:
it cannot change a READY / NEEDS_FIXES / ESCALATE_TO_HUMAN outcome.
Privacy: only packet IDs, decisions, and rule titles are sent — never
note excerpts, patient/member IDs, or document contents. Any failure
degrades gracefully. Stdlib urllib only — no extra dependency.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import CrewState

PROMPT = """You are a prior-authorization operations assistant. A deterministic
rules engine already checked each document packet below (READY = complete,
human still reviews; NEEDS_FIXES = correctable document problems;
ESCALATE_TO_HUMAN = wrong-patient/privacy/coverage risk). Do not change any
decision and do not give medical or coverage advice. In at most 8 short
bullet points, explain in plain language what a human should fix or verify
first, most urgent first.

{exceptions}
"""


def _exceptions_text(state: CrewState) -> str:
    lines = []
    for r in state.results:
        if r.decision and r.decision.value != "READY":
            rules = "; ".join(f"{f.rule_id} {f.title}" for f in r.findings)
            lines.append(f"- {r.packet.packet_id} ({r.decision.value}): {rules}")
    return "\n".join(lines) or "(no exceptions — every packet is complete)"


def maybe_explain(state: CrewState, timeout: float = 60.0) -> tuple[str, str]:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
    payload = json.dumps({
        "model": model, "stream": False,
        "prompt": PROMPT.format(exceptions=_exceptions_text(state)),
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
