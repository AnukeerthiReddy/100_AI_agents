"""Real LangGraph wiring of the same research nodes.

Requires: pip install langgraph   (see requirements.txt)
The core pipeline deliberately does not depend on it, so tests/CI run
anywhere; this module proves the identical node/state architecture on
LangGraph itself. Written against the documented LangGraph API
(StateGraph / add_node / add_edge / START / END); it was not executed
in the build environment, where LangGraph is not installed — the CLI
exits 2 with an install hint in that case.
"""
from __future__ import annotations

from typing import TypedDict

from .data import intake_node
from .models import ResearchState
from .nodes import (compliance_node, enrich_node, route_node, score_node,
                    verify_node)
from .ollama_client import maybe_explain


class GraphState(TypedDict, total=False):
    research: ResearchState
    use_ollama: bool


def _wrap(fn):
    def node(state: GraphState) -> GraphState:
        return {"research": fn(state["research"])}
    return node


def _llm_node(state: GraphState) -> GraphState:
    research = state["research"]
    if state.get("use_ollama"):
        research.llm_explanation, research.llm_status = maybe_explain(
            research)
        research.nodes_run.append("llm_explain")
    return {"research": research}


def build_langgraph():
    """Compile: intake -> enrich -> verify -> score -> compliance ->
    route -> [llm]."""
    from langgraph.graph import END, START, StateGraph

    g = StateGraph(GraphState)
    g.add_node("intake_dedupe", _wrap(intake_node))
    g.add_node("enrich", _wrap(enrich_node))
    g.add_node("verify", _wrap(verify_node))
    g.add_node("score", _wrap(score_node))
    g.add_node("compliance", _wrap(compliance_node))
    g.add_node("route", _wrap(route_node))
    g.add_node("llm_explain", _llm_node)
    g.add_edge(START, "intake_dedupe")
    g.add_edge("intake_dedupe", "enrich")
    g.add_edge("enrich", "verify")
    g.add_edge("verify", "score")
    g.add_edge("score", "compliance")
    g.add_edge("compliance", "route")
    g.add_edge("route", "llm_explain")
    g.add_edge("llm_explain", END)
    return g.compile()


def research_with_langgraph(raw: dict,
                            use_ollama: bool = False) -> ResearchState:
    app = build_langgraph()
    result = app.invoke({"research": ResearchState(raw=raw),
                         "use_ollama": use_ollama})
    return result["research"]
