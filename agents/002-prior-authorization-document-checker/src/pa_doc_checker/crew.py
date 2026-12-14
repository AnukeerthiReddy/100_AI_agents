"""Dependency-free crew runner: the four specialist roles in sequence.

This is the default (mock/CI) mode — stdlib only, no model, no key.
crewai_adapter.py wires the identical role functions into a real CrewAI
Crew for the framework-native path; decisions are the same either way
because the deterministic roles always run and decide first.
"""
from __future__ import annotations

from .data import parse_dataset
from .models import CrewState
from .roles import CREW_ROLES


def run_crew(state: CrewState) -> CrewState:
    for _name, role_fn, _goal in CREW_ROLES:
        state = role_fn(state)
    return state


def check_packets(raw: dict, use_ollama: bool = False) -> CrewState:
    """Check a packet batch dict -> CrewState with decisions + audit."""
    state = run_crew(parse_dataset(raw))
    if use_ollama:
        # Post-decision explainer only; can never change a decision.
        from .ollama_client import maybe_explain
        state.llm_explanation, state.llm_status = maybe_explain(state)
    return state
