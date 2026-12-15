"""Typed state for the lead research & enrichment agent.

All data is synthetic in the samples/evals: fictional companies and
business-contact pseudonyms only. The agent researches and routes leads
for a human; it has no outreach/sending surface of any kind.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Decision(str, Enum):
    QUALIFIED_FOR_HUMAN_REVIEW = "QUALIFIED_FOR_HUMAN_REVIEW"
    NURTURE = "NURTURE"
    NEEDS_DATA = "NEEDS_DATA"
    DISQUALIFIED = "DISQUALIFIED"
    SUPPRESSED_DO_NOT_CONTACT = "SUPPRESSED_DO_NOT_CONTACT"


class Severity(str, Enum):
    CRITICAL = "critical"  # compliance-critical: CLI exit 1
    MAJOR = "major"
    WARNING = "warning"


# Rule catalogue: id -> (node, title, severity). Single source of truth for
# the audit trail, the report, and the README rules table.
RULES: dict[str, tuple[str, str, Severity]] = {
    "LR001": ("intake", "Duplicate lead", Severity.MAJOR),
    "LR002": ("verify", "Missing company domain", Severity.MAJOR),
    "LR003": ("verify", "Invalid email format", Severity.MAJOR),
    "LR004": ("verify", "Email domain does not match company domain",
              Severity.MAJOR),
    "LR005": ("compliance", "Personal email domain", Severity.MAJOR),
    "LR006": ("compliance", "Suppressed / do-not-contact", Severity.CRITICAL),
    "LR007": ("compliance", "Missing consent / lawful-basis flag",
              Severity.CRITICAL),
    "LR008": ("verify", "Stale enrichment data", Severity.WARNING),
    "LR009": ("enrich", "Enrichment source conflict", Severity.WARNING),
    "LR010": ("score", "Industry outside ICP", Severity.MAJOR),
    "LR011": ("score", "Employee count outside ICP band", Severity.MAJOR),
    "LR012": ("score", "Region outside ICP", Severity.MAJOR),
    "LR013": ("score", "No tech-stack fit", Severity.WARNING),
    "LR014": ("score", "Weak or no intent signal", Severity.WARNING),
    "LR015": ("score", "Contact title not in target set", Severity.WARNING),
    "LR016": ("score", "Low data completeness / confidence", Severity.MAJOR),
    "LR017": ("compliance",
              "Sensitive attribute present — inference refused",
              Severity.CRITICAL),
}

# Routing precedence (route node): SUPPRESSED (LR006) first, then
# NEEDS_DATA blockers, then hard ICP disqualifiers, then score bands.
NEEDS_DATA_RULES = {"LR001", "LR002", "LR003", "LR004", "LR005", "LR007",
                    "LR016", "LR017"}
HARD_DISQUALIFY_RULES = {"LR010", "LR011", "LR012"}
COMPLIANCE_CRITICAL_RULES = {rid for rid, (_, _, sev) in RULES.items()
                             if sev is Severity.CRITICAL}

PERSONAL_EMAIL_DOMAINS = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com",
    "icloud.com", "proton.me", "protonmail.com", "gmx.com", "mail.com",
}

# Field names that must never be used for targeting/scoring. Presence is
# flagged (LR017), the value is never echoed, scored, or briefed.
SENSITIVE_FIELDS = {
    "age", "age_band", "gender", "sex", "race", "ethnicity", "religion",
    "religious_belief", "health", "health_status", "disability",
    "political_affiliation", "political_opinion", "sexual_orientation",
    "national_origin", "marital_status", "pregnancy", "genetic_data",
    "biometric_data", "trade_union", "criminal_history",
}

NEXT_STEPS = {
    "LR001": "Merge into the canonical lead record; keep one owner.",
    "LR002": "Find and verify the company's business domain, then re-run.",
    "LR003": "Correct the email address from a verified business source.",
    "LR004": "Verify the contact actually works at this company.",
    "LR005": "Obtain a business email address; do not use the personal one.",
    "LR006": "Do not contact. Keep on the suppression list; no override "
             "without documented consent.",
    "LR007": "Record a lawful basis (e.g. consent / legitimate-interest "
             "assessment) before any outreach.",
    "LR008": "Refresh enrichment from an approved source before outreach.",
    "LR009": "Reconcile the conflicting fields against the source of truth.",
    "LR010": "Outside ICP industry — archive unless ICP changes.",
    "LR011": "Outside ICP size band — archive unless ICP changes.",
    "LR012": "Outside ICP region — archive unless ICP changes.",
    "LR013": "No known tech fit — confirm stack before prioritising.",
    "LR014": "No recent intent — nurture until a signal appears.",
    "LR015": "Find a contact in a target role, or confirm this contact "
             "owns the problem.",
    "LR016": "Enrich the missing fields from approved sources, then re-run.",
    "LR017": "Remove the sensitive attribute from the record; never use "
             "it for targeting or scoring.",
}


@dataclass
class Finding:
    rule_id: str
    detail: str
    evidence: str = ""

    @property
    def node(self) -> str:
        return RULES[self.rule_id][0]

    @property
    def title(self) -> str:
        return RULES[self.rule_id][1]

    @property
    def severity(self) -> Severity:
        return RULES[self.rule_id][2]

    @property
    def next_step(self) -> str:
        return NEXT_STEPS[self.rule_id]

    def to_dict(self) -> dict:
        return {"rule_id": self.rule_id, "node": self.node,
                "title": self.title, "severity": self.severity.value,
                "detail": self.detail, "evidence": self.evidence,
                "next_step": self.next_step}


@dataclass
class AuditEntry:
    rule_id: str
    status: str  # "pass" | "fail" | "skipped"
    note: str = ""

    def to_dict(self) -> dict:
        return {"rule_id": self.rule_id, "status": self.status,
                "note": self.note}


@dataclass
class ScoreFactor:
    factor: str
    points: float
    max_points: float
    explanation: str
    source: str = ""

    def to_dict(self) -> dict:
        return {"factor": self.factor, "points": round(self.points, 2),
                "max_points": self.max_points,
                "explanation": self.explanation, "source": self.source}


@dataclass
class ICP:
    target_industries: list[str]
    employee_min: int
    employee_max: int
    regions: list[str]
    tech_keywords: list[str]
    target_titles: list[str]
    min_score: float = 70.0
    nurture_score: float = 45.0
    max_enrichment_age_days: int = 90


@dataclass
class Lead:
    lead_id: str
    company_name: str
    company_domain: str | None = None
    contact_name: str = ""       # pseudonym in samples, e.g. "Contact A"
    contact_title: str = ""
    email: str | None = None
    region: str | None = None
    industry: str | None = None
    employee_count: int | None = None
    consent_basis: str | None = None
    source: str = ""
    sensitive_fields_present: list[str] = field(default_factory=list)


@dataclass
class LeadResult:
    lead: Lead
    findings: list[Finding] = field(default_factory=list)
    audit: list[AuditEntry] = field(default_factory=list)
    score_factors: list[ScoreFactor] = field(default_factory=list)
    provenance: dict = field(default_factory=dict)
    enriched: dict = field(default_factory=dict)
    decision: Decision | None = None
    brief: dict | None = None
    next_step: str = ""

    @property
    def score(self) -> float:
        return round(sum(f.points for f in self.score_factors), 2)

    @property
    def rule_ids(self) -> list[str]:
        return [f.rule_id for f in self.findings]

    def add(self, rule_id: str, detail: str, evidence: str = "") -> None:
        if rule_id not in self.rule_ids:
            self.findings.append(Finding(rule_id, detail, evidence))

    def to_dict(self) -> dict:
        lead = self.lead
        return {
            "lead_id": lead.lead_id,
            "company_name": lead.company_name,
            "company_domain": lead.company_domain,
            "contact_title": lead.contact_title,
            "decision": self.decision.value if self.decision else None,
            "score": self.score,
            "score_factors": [f.to_dict() for f in self.score_factors],
            "findings": [f.to_dict() for f in self.findings],
            "audit_trail": [a.to_dict() for a in self.audit],
            "provenance": self.provenance,
            "enriched": self.enriched,
            "brief": self.brief,
            "next_step": self.next_step,
        }


@dataclass
class ResearchState:
    raw: dict
    as_of: date | None = None
    icp: ICP | None = None
    results: list[LeadResult] = field(default_factory=list)
    enrichment: dict = field(default_factory=dict)
    nodes_run: list[str] = field(default_factory=list)
    llm_explanation: str = ""
    llm_status: str = "not requested"

    def summary(self) -> dict:
        counts = {d.value: 0 for d in Decision}
        for r in self.results:
            if r.decision:
                counts[r.decision.value] += 1
        return {"leads": len(self.results), "decisions": counts}

    def ranked(self) -> list[LeadResult]:
        """Deterministic ranking: decision priority, score desc, lead_id."""
        order = {d: i for i, d in enumerate([
            Decision.QUALIFIED_FOR_HUMAN_REVIEW, Decision.NURTURE,
            Decision.NEEDS_DATA, Decision.DISQUALIFIED,
            Decision.SUPPRESSED_DO_NOT_CONTACT])}
        return sorted(self.results,
                      key=lambda r: (order.get(r.decision, 99), -r.score,
                                     r.lead.lead_id))
