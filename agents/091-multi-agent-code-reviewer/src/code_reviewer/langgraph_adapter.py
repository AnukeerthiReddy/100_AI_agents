"""Real LangGraph wiring of the same reviewer nodes.

Requires: pip install langgraph   (see requirements.txt)
The core pipeline deliberately does not depend on it, so tests/CI run anywhere;
this module proves the identical node/state architecture on LangGraph itself.
"""
from __future__ import annotations

from typing import TypedDict

from .models import ReviewState
from .reviewers import (coordinator_node, correctness_reviewer, parse_node,
                        security_reviewer, style_reviewer)


class GraphState(TypedDict, total=False):
    review: ReviewState


def _wrap(fn):
    def node(state: GraphState) -> GraphState:
        return {"review": fn(state["review"])}
    return node


def build_langgraph():
    """Compile: parse -> security -> correctness -> style -> coordinator."""
    from langgraph.graph import END, START, StateGraph

    g = StateGraph(GraphState)
    g.add_node("parse", _wrap(parse_node))
    g.add_node("security_reviewer", _wrap(security_reviewer))
    g.add_node("correctness_reviewer", _wrap(correctness_reviewer))
    g.add_node("style_reviewer", _wrap(style_reviewer))
    g.add_node("coordinator", _wrap(coordinator_node))
    g.add_edge(START, "parse")
    g.add_edge("parse", "security_reviewer")
    g.add_edge("security_reviewer", "correctness_reviewer")
    g.add_edge("correctness_reviewer", "style_reviewer")
    g.add_edge("style_reviewer", "coordinator")
    g.add_edge("coordinator", END)
    return g.compile()


def review_with_langgraph(source: str, filename: str = "<input>") -> ReviewState:
    app = build_langgraph()
    result = app.invoke({"review": ReviewState(filename=filename, source=source)})
    return result["review"]
