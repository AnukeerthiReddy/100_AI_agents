"""Dependency-free graph runner (default / CI / mock mode).

Nodes are plain ``state -> state`` functions, so the identical pipeline
also runs on real LangGraph via langgraph_adapter.py.
"""
from __future__ import annotations

from .data import intake_node
from .models import ResearchState
from .nodes import (compliance_node, enrich_node, route_node, score_node,
                    verify_node)
from .ollama_client import maybe_explain

PIPELINE = [intake_node, enrich_node, verify_node, score_node,
            compliance_node, route_node]


def research(raw: dict, use_ollama: bool = False,
             ollama_timeout: float = 60.0) -> ResearchState:
    state = ResearchState(raw=raw)
    for node in PIPELINE:
        state = node(state)
    if use_ollama:
        # Explanation only, AFTER decisions are fixed — the LLM cannot
        # change a score, a decision, or a brief.
        state.llm_explanation, state.llm_status = maybe_explain(
            state, timeout=ollama_timeout)
        state.nodes_run.append("llm_explain")
    return state
