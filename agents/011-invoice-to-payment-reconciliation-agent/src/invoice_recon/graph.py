"""Dependency-free graph runner (default / CI / mock mode).

Nodes are plain ``state -> state`` functions, so the identical pipeline
also runs on real LangGraph via langgraph_adapter.py.
"""
from __future__ import annotations

from .data import extract_normalize
from .models import ReconState
from .nodes import coordinator_node, decision_node, match_node, variance_node
from .ollama_client import maybe_explain

PIPELINE = [extract_normalize, match_node, variance_node, decision_node]


def reconcile(raw: dict, use_ollama: bool = False,
              ollama_timeout: float = 60.0) -> ReconState:
    state = ReconState(raw=raw)
    for node in PIPELINE:
        state = node(state)
    if use_ollama:
        # Explanation only, AFTER decisions are fixed — the LLM cannot
        # change a PAY/HOLD/ESCALATE outcome.
        state.llm_explanation, state.llm_status = maybe_explain(
            state, timeout=ollama_timeout)
        state.nodes_run.append("llm_explain")
    return coordinator_node(state)
