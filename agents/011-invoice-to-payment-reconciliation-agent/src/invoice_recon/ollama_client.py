"""Optional plain-language variance explainer via a local Ollama server.

Env: OLLAMA_HOST (default http://localhost:11434),
     OLLAMA_MODEL (default llama3.1:8b — open weights).
Runs only AFTER deterministic decisions are fixed and returns text only:
it cannot change a PAY/HOLD/ESCALATE outcome or any amount. Bank details
are never sent to the model. Any failure degrades gracefully.
Stdlib urllib only — no extra dependency.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import ReconState

PROMPT = """You are an accounts-payable analyst. A deterministic rules engine
already decided each invoice below (PAY = recommend payment, HOLD = correctable
exception, ESCALATE = possible fraud/duplicate). Do not change any decision.
In at most 8 short bullet points, explain in plain language why the held and
escalated invoices need attention and what a human should check next.

{exceptions}
"""


def _exceptions_text(state: ReconState) -> str:
    lines = []
    for r in state.results:
        if r.decision and r.decision.value != "PAY":
            rules = "; ".join(f"{f.rule_id} {f.title}" for f in r.findings)
            lines.append(f"- {r.invoice.invoice_id} ({r.decision.value}, "
                         f"{r.invoice.currency} {r.invoice.total}): {rules}")
    return "\n".join(lines) or "(no exceptions — every invoice matched cleanly)"


def maybe_explain(state: ReconState, timeout: float = 60.0) -> tuple[str, str]:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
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
