"""Optional open-source LLM reviewer via a local Ollama server.

Env: OLLAMA_HOST (default http://localhost:11434),
     OLLAMA_MODEL (default qwen2.5-coder:7b — code-tuned, open weights).
Any failure (server absent, model not pulled, timeout) degrades gracefully:
the deterministic findings still stand and llm_status explains the skip.
Stdlib urllib only — no extra dependency.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import ReviewState

PROMPT = """You are a senior code reviewer. The static analyzers already found:
{findings}

Review this Python file for issues static checks miss (logic errors, API misuse,
missing validation). Reply with at most 5 short bullet points, each starting
with the line number. If nothing else stands out, say so in one line.

```python
{source}
```"""


def maybe_llm_review(state: ReviewState, timeout: float = 60.0) -> tuple[str, str]:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:7b")
    findings = "\n".join(
        f"- L{f.line} [{f.severity.value}] {f.title}" for f in state.findings) or "(none)"
    payload = json.dumps({
        "model": model, "stream": False,
        "prompt": PROMPT.format(findings=findings, source=state.source[:8000]),
    }).encode()
    req = urllib.request.Request(f"{host}/api/generate", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        return data.get("response", "").strip(), f"ok ({model} via {host})"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return "", f"skipped — Ollama unreachable at {host} ({e.__class__.__name__}); " \
                   f"start it and `ollama pull {model}` to enable LLM comments"
