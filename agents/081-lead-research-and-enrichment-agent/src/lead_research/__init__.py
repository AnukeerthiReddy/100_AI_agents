"""Agent #81 — lead research & enrichment agent.

Deterministic ICP-fit + intent scoring with compliance gates
(suppression, lawful basis, personal-email, sensitive-attribute
refusal) over local synthetic enrichment sources. LangGraph
architecture, open-source model first (llama3.1:8b via Ollama,
optional, explanation only). Research/routing only: there is no
outreach-sending tool, and a human approves any contact.
"""
from .graph import research
from .models import Decision, ResearchState

__all__ = ["research", "Decision", "ResearchState"]
__version__ = "0.1.0"
