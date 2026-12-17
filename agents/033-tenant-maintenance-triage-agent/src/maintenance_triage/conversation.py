"""Dependency-free AG2-style conversation runner (default/CI mode).

Roles are plain ``state -> state`` functions, so the identical
conversation also runs on real AG2 via ag2_adapter.py.
"""
from __future__ import annotations

from .data import intake
from .models import TriageState
from .ollama_client import maybe_explain
from .roles import ROLE_PIPELINE


def triage(raw: dict, use_ollama: bool = False,
           ollama_timeout: float = 60.0) -> TriageState:
    state = TriageState(raw=raw)
    state = intake(state)
    for role in ROLE_PIPELINE:
        state = role(state)
    if use_ollama:
        # Explanation only, AFTER decisions are fixed — the LLM cannot
        # change a score, band, or decision.
        state.llm_explanation, state.llm_status = maybe_explain(
            state, timeout=ollama_timeout)
        state.roles_run.append("OllamaNarrator")
    return state
