"""Data model for Agent #33 — tenant maintenance triage.

Deterministic rules make every decision; the optional Ollama narrator
only explains afterwards. All dispatch/spend outcomes are
RECOMMENDATIONS for a human approver — this package deliberately has
no dispatch, messaging, or payment surface.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Decision(str, Enum):
    EMERGENCY_ESCALATE = "EMERGENCY_ESCALATE"
    DUPLICATE_OF_OPEN = "DUPLICATE_OF_OPEN"
    NEEDS_INFO = "NEEDS_INFO"
    ROUTE_TO_PROPERTY_MANAGER = "ROUTE_TO_PROPERTY_MANAGER"
    VENDOR_CALLBACK = "VENDOR_CALLBACK"
    ROOT_CAUSE_REVIEW = "ROOT_CAUSE_REVIEW"
    DISPATCH_RECOMMENDED = "DISPATCH_RECOMMENDED"
    SCHEDULE_RECOMMENDED = "SCHEDULE_RECOMMENDED"


# Decision precedence, highest first (Coordinator applies this order).
DECISION_PRECEDENCE = [
    Decision.EMERGENCY_ESCALATE,
    Decision.DUPLICATE_OF_OPEN,
    Decision.NEEDS_INFO,
    Decision.ROUTE_TO_PROPERTY_MANAGER,
    Decision.VENDOR_CALLBACK,
    Decision.ROOT_CAUSE_REVIEW,
    Decision.DISPATCH_RECOMMENDED,
    Decision.SCHEDULE_RECOMMENDED,
]

# rule_id -> (owning role, title, severity)
RULES: dict[str, tuple[str, str, str]] = {
    "MT001": ("HistoryChecker", "Duplicate of an open ticket", "major"),
    "MT002": ("Intake", "Unit missing", "major"),
    "MT003": ("Intake", "Description too short / vague", "major"),
    "MT004": ("SafetyScreener", "Life-safety emergency keywords", "critical"),
    "MT005": ("SafetyScreener", "Habitability-urgent condition", "major"),
    "MT006": ("TradeClassifier",
              "Possibly tenant-responsibility item (human decides; "
              "never auto-charged)", "warning"),
    "MT007": ("HistoryChecker", "Recent repair / warranty callback",
              "major"),
    "MT008": ("Coordinator", "Access information missing", "major"),
    "MT009": ("Coordinator", "No photo evidence for leak/damage",
              "warning"),
    "MT010": ("Coordinator", "Estimate above approval threshold",
              "warning"),
    "MT011": ("HistoryChecker",
              "Repeat issue — root-cause review", "major"),
    "MT012": ("PriorityScorer",
              "Tenant-stated essential-service dependency", "major"),
    "MT013": ("Intake", "Out of scope (not maintenance)", "major"),
    "MT014": ("TradeClassifier", "Trade could not be classified",
              "warning"),
    "MT015": ("PriorityScorer", "SLA age risk for priority band",
              "warning"),
}

CRITICAL_RULES = {"MT004"}

TRADES = [
    "plumbing", "electrical", "hvac", "appliance",
    "locksmith/security", "pest", "general/handyman",
    "exterior/roofing", "common-area",
]

# Priority bands: (band, label, SLA target hours). Score thresholds in
# band_for_score(); MT004 floors at P0 and MT005 floors at P1, and a
# tenant-stated essential-service dependency (MT012) bumps one band.
BANDS = {
    "P0": ("emergency", 1),
    "P1": ("urgent", 24),
    "P2": ("high", 72),
    "P3": ("routine", 168),
    "P4": ("planned", 336),
}


def band_for_score(score: float) -> str:
    """Score-only band (rule floors/bumps are applied on top)."""
    if score >= 85:
        return "P0"
    if score >= 70:
        return "P1"
    if score >= 50:
        return "P2"
    if score >= 30:
        return "P3"
    return "P4"


@dataclass
class Policy:
    approval_threshold_usd: float = 500.0
    warranty_callback_days: int = 90
    repeat_window_days: int = 180
    repeat_threshold: int = 3  # occurrences incl. current ticket


@dataclass
class Ticket:
    ticket_id: str
    unit: str | None
    description: str  # PII-scrubbed at intake
    category_hint: str | None = None
    submitted_at: datetime | None = None
    permission_to_enter: bool | None = None
    availability: str = ""
    pets_secured: bool | None = None
    photo_count: int = 0
    estimated_cost_usd: float | None = None
    essential_service_dependency: bool = False  # only as stated


@dataclass
class Finding:
    rule_id: str
    title: str
    severity: str
    role: str
    evidence: str
    next_step: str


@dataclass
class AuditEntry:
    rule_id: str
    role: str
    status: str  # pass | fail | skipped
    note: str = ""


@dataclass
class ScoreFactor:
    name: str
    points: float
    max_points: float
    why: str


@dataclass
class TicketResult:
    ticket: Ticket
    trade: str | None = None
    category: str | None = None
    findings: list[Finding] = field(default_factory=list)
    audit: list[AuditEntry] = field(default_factory=list)
    score: float = 0.0
    score_factors: list[ScoreFactor] = field(default_factory=list)
    band: str = "P4"
    decision: Decision | None = None
    hazards: list[str] = field(default_factory=list)
    age_hours: float = 0.0
    duplicate_of: str | None = None
    cost_approval_required: bool = False
    tenant_message_draft: str = ""
    work_order_draft: dict = field(default_factory=dict)
    next_step: str = ""

    @property
    def rule_ids(self) -> list[str]:
        return sorted(f.rule_id for f in self.findings)

    @property
    def sla_hours(self) -> int:
        return BANDS[self.band][1]


@dataclass
class TriageState:
    raw: dict
    reference_time: datetime | None = None
    policy: Policy = field(default_factory=Policy)
    results: list[TicketResult] = field(default_factory=list)
    open_tickets: list[dict] = field(default_factory=list)
    repair_history: list[dict] = field(default_factory=list)
    transcript: list[dict] = field(default_factory=list)
    roles_run: list[str] = field(default_factory=list)
    redacted_field_count: int = 0
    llm_explanation: str = ""
    llm_status: str = "not requested"

    def ranked(self) -> list[TicketResult]:
        order = {d: i for i, d in enumerate(DECISION_PRECEDENCE)}
        return sorted(
            self.results,
            key=lambda r: (order.get(r.decision, 99), -r.score,
                           r.ticket.ticket_id))

    def summary(self) -> dict:
        counts: dict[str, int] = {}
        for r in self.results:
            key = r.decision.value if r.decision else "UNDECIDED"
            counts[key] = counts.get(key, 0) + 1
        return {"tickets": len(self.results), "decisions": counts}
