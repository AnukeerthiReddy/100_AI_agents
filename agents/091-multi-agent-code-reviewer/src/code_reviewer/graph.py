"""Dependency-free graph runner: same nodes/state as the LangGraph version.

This is what CI and mock mode use — zero installs, zero API keys. When
LangGraph is installed, langgraph_adapter.build_langgraph() wires the exact
same node functions into a real StateGraph.
"""
from __future__ import annotations

from .models import ReviewState
from .ollama_client import maybe_llm_review
from .reviewers import (coordinator_node, correctness_reviewer, parse_node,
                        security_reviewer, style_reviewer)

NODES = [parse_node, security_reviewer, correctness_reviewer, style_reviewer]


def llm_node(state: ReviewState) -> ReviewState:
    state.trace.append("llm_reviewer")
    state.llm_comments, state.llm_status = maybe_llm_review(state)
    return state


def review_source(source: str, filename: str = "<input>", use_llm: bool = False) -> ReviewState:
    state = ReviewState(filename=filename, source=source)
    for node in NODES:
        state = node(state)
    if use_llm:
        state = llm_node(state)
    return coordinator_node(state)


def review_file(path: str, use_llm: bool = False) -> ReviewState:
    with open(path, encoding="utf-8", errors="replace") as fh:
        return review_source(fh.read(), filename=path, use_llm=use_llm)
