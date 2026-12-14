"""Agent #11 — invoice-to-payment reconciliation agent.

Deterministic 3-way match (invoice / purchase order / goods receipt)
plus duplicate-payment and bank-detail fraud signals. LangGraph
architecture, open-source model first (llama3.1:8b via Ollama, optional,
explanation only). Recommendation only: no payment-execution tool exists.
"""
from .graph import reconcile
from .models import Decision, ReconState

__all__ = ["reconcile", "Decision", "ReconState"]
__version__ = "0.1.0"
