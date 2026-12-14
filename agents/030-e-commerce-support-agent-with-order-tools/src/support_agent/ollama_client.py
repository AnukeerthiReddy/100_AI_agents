"""Optional open-source LLM phrasing via a local Ollama server.

The model only rephrases verified tool output. Its text is validated:
any number or order ID not present in the facts discards the rephrase
and the deterministic template is used instead. Stdlib urllib only.
Env: OLLAMA_HOST (default http://localhost:11434),
     OLLAMA_MODEL (default llama3.2:3b — small open-weights model).
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_ORDER_ID = re.compile(r"ORD-\d+", re.IGNORECASE)


def phrasing_is_grounded(candidate: str, facts: str) -> bool:
    """True iff every number / order ID in candidate already appears in facts."""
    fact_numbers = set(_NUMBER.findall(facts))
    if any(n not in fact_numbers for n in _NUMBER.findall(candidate)):
        return False
    fact_ids = {i.upper() for i in _ORDER_ID.findall(facts)}
    return all(i.upper() in fact_ids for i in _ORDER_ID.findall(candidate))


def maybe_rephrase(facts: str, timeout: float = 30.0) -> tuple[str, str]:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
    prompt = ("Rephrase this customer-support reply warmly in 2-3 sentences. "
              "Do not add, remove, or change any facts, numbers, dates, or "
              f"order IDs.\n\n{facts}")
    payload = json.dumps({"model": model, "stream": False,
                          "prompt": prompt}).encode()
    req = urllib.request.Request(f"{host}/api/generate", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return facts, (f"skipped — Ollama unreachable at {host} "
                       f"({e.__class__.__name__}); template reply used. "
                       f"Start it and `ollama pull {model}` to enable phrasing")
    candidate = (data.get("response") or "").strip()
    if not candidate or not phrasing_is_grounded(candidate, facts):
        return facts, "discarded — model phrasing introduced unverified facts"
    return candidate, f"ok ({model} via {host}, grounding-checked)"
