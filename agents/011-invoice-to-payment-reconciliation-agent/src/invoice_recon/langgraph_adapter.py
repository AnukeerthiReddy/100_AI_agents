"""Real LangGraph wiring of the same reconciliation nodes.

Requires: pip install langgraph   (see requirements.txt)
The core pipeline deliberately does not depend on it, so tests/CI run
anywhere; this module proves the identical node/state architecture on
LangGraph itself.
"""
from __future__ import annotations

from typing import TypedDict

from .data import extract_normalize
from .models import ReconState
from .nodes import coordinator_node, decision_node, match_node, variance_node
from .ollama_client import maybe_explain


class GraphState(TypedDict, total=False):
    recon: ReconState
    use_ollama: bool


def _wrap(fn):
    def node(state: GraphState) -> GraphState:
        return {"recon": fn(state["recon"])}
    return node


def _llm_node(state: GraphState) -> GraphState:
    recon = state["recon"]
    if state.get("use_ollama"):
        recon.llm_explanation, recon.llm_status = maybe_explain(recon)
        recon.nodes_run.append("llm_explain")
    return {"recon": recon}


def build_langgraph():
    """Compile: extract -> match -> variance -> decision -> [llm] -> coordinator."""
    from langgraph.graph import END, START, StateGraph

    g = StateGraph(GraphState)
    g.add_node("extract_normalize", _wrap(extract_normalize))
    g.add_node("match", _wrap(match_node))
    g.add_node("variance", _wrap(variance_node))
    g.add_node("decision", _wrap(decision_node))
    g.add_node("llm_explain", _llm_node)
    g.add_node("coordinator", _wrap(coordinator_node))
    g.add_edge(START, "extract_normalize")
    g.add_edge("extract_normalize", "match")
    g.add_edge("match", "variance")
    g.add_edge("variance", "decision")
    g.add_edge("decision", "llm_explain")
    g.add_edge("llm_explain", "coordinator")
    g.add_edge("coordinator", END)
    return g.compile()


def reconcile_with_langgraph(raw: dict, use_ollama: bool = False) -> ReconState:
    app = build_langgraph()
    result = app.invoke({"recon": ReconState(raw=raw), "use_ollama": use_ollama})
    return result["recon"]
