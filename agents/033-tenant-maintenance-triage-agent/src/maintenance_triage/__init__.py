"""Agent #33 — tenant maintenance triage agent.

AG2-style multi-agent conversation (Intake -> SafetyScreener ->
TradeClassifier -> PriorityScorer -> HistoryChecker -> Coordinator)
with deterministic rules for every decision and an optional local
open-source LLM narrator (mistral:7b via Ollama, explanation only).
Recommendations only: there is no dispatch, tenant-messaging, or
payment tool, and a human approves any dispatch or spend.
"""
from .conversation import triage
from .models import Decision, TriageState

__all__ = ["triage", "Decision", "TriageState"]
__version__ = "0.1.0"
