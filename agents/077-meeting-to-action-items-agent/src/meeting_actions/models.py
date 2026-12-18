"""Typed records for the meeting-to-action-items agent.

The deterministic core uses plain dataclasses (stdlib only). The optional
Pydantic AI adapter mirrors these shapes with Pydantic models so an LLM's
proposals are schema-validated before the same rules run on them.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

# Action statuses. Every status is a *draft* state: a human confirms before
# anything is tracked, sent, or assigned in a real system.
READY_TO_TRACK = "READY_TO_TRACK"
NEEDS_OWNER = "NEEDS_OWNER"
NEEDS_DUE_DATE = "NEEDS_DUE_DATE"
NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
DUPLICATE_OF_OPEN = "DUPLICATE_OF_OPEN"
BLOCKED = "BLOCKED"

DECISION = "decision"
ACTION = "action"
QUESTION = "question"
BLOCKER = "blocker"


@dataclass
class Finding:
    rule_id: str
    severity: str  # critical | major | warning
    title: str
    evidence: str
    next_step: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Item:
    """One extracted decision / action / question / blocker."""

    item_id: str
    kind: str
    text: str
    speaker: str = ""
    owner: Optional[str] = None
    owner_raw: Optional[str] = None
    due_date: Optional[str] = None  # ISO date, only when actually stated/derivable
    due_raw: Optional[str] = None
    status: str = NEEDS_CONFIRMATION
    confidence: str = "high"  # high | medium | low
    source: str = "deterministic"  # deterministic | llm-proposal
    findings: list[Finding] = field(default_factory=list)
    audit: list[dict[str, str]] = field(default_factory=list)

    @property
    def rule_ids(self) -> list[str]:
        return [f.rule_id for f in self.findings]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["rule_ids"] = self.rule_ids
        return d


@dataclass
class MeetingResult:
    meeting_id: str
    title: str
    date: str
    attendees: list[str]
    items: list[Item]
    readiness_score: int
    readiness_band: str
    score_factors: list[dict[str, Any]]
    draft_follow_up: str
    draft_tracker_rows: list[dict[str, Any]]
    redaction_count: int = 0
    transcript_lines: int = 0

    @property
    def actions(self) -> list[Item]:
        return [i for i in self.items if i.kind == ACTION]

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for item in self.items:
            out[item.kind] = out.get(item.kind, 0) + 1
            if item.kind == ACTION:
                out[item.status] = out.get(item.status, 0) + 1
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "meeting_id": self.meeting_id,
            "title": self.title,
            "date": self.date,
            "attendees": self.attendees,
            "readiness_score": self.readiness_score,
            "readiness_band": self.readiness_band,
            "score_factors": self.score_factors,
            "counts": self.counts(),
            "redaction_count": self.redaction_count,
            "transcript_lines": self.transcript_lines,
            "items": [i.to_dict() for i in self.items],
            "draft_follow_up": self.draft_follow_up,
            "draft_tracker_rows": self.draft_tracker_rows,
            "human_approval_required": True,
        }
