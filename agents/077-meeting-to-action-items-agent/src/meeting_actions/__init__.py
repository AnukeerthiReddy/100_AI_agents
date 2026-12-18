"""Agent #77 — Meeting-to-Action-Items Agent (Pydantic AI, phi4-mini via Ollama).

Deterministic extraction + MA001-MA015 validation by default (stdlib only);
optional Pydantic AI typed-proposal extraction and Ollama narrator.
Drafts only: nothing is sent, assigned, or tracked without a human.
"""
from .data import load_meetings
from .extract import Extractor, parse_due
from .models import Item, MeetingResult
from .rules import build_result, validate

__all__ = ["Extractor", "Item", "MeetingResult", "build_result",
           "load_meetings", "parse_due", "validate"]
__version__ = "0.1.0"
