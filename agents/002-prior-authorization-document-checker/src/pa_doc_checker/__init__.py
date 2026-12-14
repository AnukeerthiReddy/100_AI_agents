"""Agent #2 — prior-authorization document checker.

A CrewAI-style specialist crew checks whether a prior-authorization
document packet is complete and internally consistent against the payer's
requirements checklist: READY / NEEDS_FIXES / ESCALATE_TO_HUMAN with rule
IDs, evidence, a fix checklist, and a full audit trail. Deterministic
rules decide; an optional local open-source model (qwen2.5:7b via Ollama)
only explains afterwards. Document/workflow assistant only — not medical
advice, not a coverage/approval decision, submits nothing to any payer.
"""
from .crew import check_packets
from .models import CrewState, Decision

__all__ = ["check_packets", "Decision", "CrewState"]
__version__ = "0.1.0"
