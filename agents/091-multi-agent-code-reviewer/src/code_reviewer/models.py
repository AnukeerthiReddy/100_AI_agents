"""Core data models. Dependency-free (stdlib only)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

    @property
    def rank(self) -> int:
        return {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}[self.value]


@dataclass
class Finding:
    rule_id: str
    category: str  # security | correctness | style
    severity: Severity
    line: int
    title: str
    message: str
    suggestion: str
    reviewer: str = ""
    snippet: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


@dataclass
class ReviewState:
    """Shared graph state passed node to node (mirrors a LangGraph StateGraph state)."""

    filename: str
    source: str
    findings: list[Finding] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)
    llm_comments: str = ""
    llm_status: str = "skipped (mock mode)"
    verdict: str = ""
    summary: dict = field(default_factory=dict)
