"""Reviewer agents: each is a graph node (state -> state).

Nodes are plain functions over ReviewState so the same code runs under the
dependency-free runner (graph.py, used in CI/mock mode) and under real
LangGraph (langgraph_adapter.py) without modification.
"""
from __future__ import annotations

import ast

from . import checks
from .models import Finding, ReviewState, Severity


def parse_node(state: ReviewState) -> ReviewState:
    """Entry node: parse once, share the AST via state (stored on the object)."""
    state.trace.append("parse")
    try:
        state._tree = ast.parse(state.source)  # type: ignore[attr-defined]
    except SyntaxError as e:
        state._tree = None  # type: ignore[attr-defined]
        state.findings.append(Finding(
            "BUG000", "correctness", Severity.HIGH, e.lineno or 1,
            "Syntax error", f"Source does not parse: {e.msg}. "
            "AST checks were skipped; regex checks still ran.",
            "Fix the syntax error, then re-run the review.", reviewer="parser"))
    return state


def _run(state: ReviewState, name: str, fn) -> ReviewState:
    state.trace.append(name)
    found = fn(state.source, getattr(state, "_tree", None))
    for f in found:
        f.reviewer = name
    state.findings.extend(found)
    return state


def security_reviewer(state: ReviewState) -> ReviewState:
    """Security agent: secrets, injection, unsafe deserialization, TLS."""
    return _run(state, "security_reviewer", checks.security_checks)


def correctness_reviewer(state: ReviewState) -> ReviewState:
    """Correctness agent: bare except, mutable defaults, resource leaks."""
    return _run(state, "correctness_reviewer", checks.correctness_checks)


def style_reviewer(state: ReviewState) -> ReviewState:
    """Style/maintainability agent: TODOs, long functions/lines, docstrings."""
    return _run(state, "style_reviewer", checks.style_checks)


def coordinator_node(state: ReviewState) -> ReviewState:
    """Coordinator agent: dedupe, rank by severity, verdict + summary."""
    state.trace.append("coordinator")
    seen, unique = set(), []
    for f in state.findings:
        key = (f.rule_id, f.line, f.title)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    unique.sort(key=lambda f: (f.severity.rank, f.line, f.rule_id))
    state.findings = unique
    counts = {s.value: 0 for s in Severity}
    by_cat: dict[str, int] = {}
    for f in unique:
        counts[f.severity.value] += 1
        by_cat[f.category] = by_cat.get(f.category, 0) + 1
    state.summary = {"total": len(unique), "by_severity": counts, "by_category": by_cat}
    if counts["critical"] or counts["high"]:
        state.verdict = "REQUEST CHANGES — critical/high findings must be fixed before merge"
    elif counts["medium"]:
        state.verdict = "COMMENT — address medium findings or justify them in the PR"
    elif unique:
        state.verdict = "APPROVE with nits"
    else:
        state.verdict = "APPROVE — no findings"
    return state
