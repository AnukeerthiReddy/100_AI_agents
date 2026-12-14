"""Typed models for the prior-authorization document checker.

A packet is a *document bundle* destined for a payer. This agent checks
whether the bundle is complete and internally consistent. It never makes
a medical, coverage, or approval decision.
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import date


class Decision(enum.Enum):
    READY = "READY"                        # complete; human still reviews
    NEEDS_FIXES = "NEEDS_FIXES"            # correctable document problems
    ESCALATE_TO_HUMAN = "ESCALATE_TO_HUMAN"  # wrong-patient / privacy / coverage risk


class Severity(enum.Enum):
    WARNING = "warning"    # noted, does not block READY
    MAJOR = "major"        # blocks: NEEDS_FIXES
    CRITICAL = "critical"  # blocks: ESCALATE_TO_HUMAN


@dataclass
class Finding:
    rule_id: str
    severity: Severity
    title: str
    detail: str
    evidence: str = ""   # what was observed (identifiers redacted)
    expected: str = ""   # what the checklist requires
    fix: str = ""        # concrete next step for a human
    role: str = ""       # specialist crew role that raised it

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "title": self.title,
            "detail": self.detail,
            "evidence": self.evidence,
            "expected": self.expected,
            "fix": self.fix,
            "role": self.role,
        }


@dataclass
class Document:
    doc_id: str
    doc_type: str
    document_date: date
    patient_id: str = ""          # pseudonym only, never a real identifier
    signed: bool = False
    expires_on: date | None = None
    content_hash: str = ""


@dataclass
class RequiredDocument:
    doc_type: str
    max_age_days: int | None = None
    requires_signature: bool = False


@dataclass
class PayerRequirements:
    payer_id: str
    required_documents: list[RequiredDocument] = field(default_factory=list)
    required_justification_elements: list[str] = field(default_factory=list)
    covered_procedure_codes: list[str] = field(default_factory=list)


@dataclass
class Packet:
    packet_id: str
    patient_id: str               # pseudonym, e.g. "PT-SYN-001"
    payer_id: str
    member_id: str = ""           # synthetic in samples; treat as sensitive
    procedure_code: str = ""
    diagnosis_codes: list[str] = field(default_factory=list)
    provider_name: str = ""
    provider_npi: str = ""
    submission_deadline: date | None = None
    documents: list[Document] = field(default_factory=list)
    justification_elements_present: list[str] = field(default_factory=list)
    note_excerpt: str = ""        # synthetic text only
    requirements: PayerRequirements | None = None  # resolved checklist


@dataclass
class PacketResult:
    packet: Packet
    findings: list[Finding] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)  # every rule, pass/fail
    decision: Decision | None = None

    @property
    def fix_checklist(self) -> list[str]:
        seen: list[str] = []
        for f in self.findings:
            if f.fix and f.fix not in seen:
                seen.append(f.fix)
        return seen

    def to_dict(self) -> dict:
        p = self.packet
        return {
            "packet_id": p.packet_id,
            "patient_id": p.patient_id,
            "payer_id": p.payer_id,
            "procedure_code": p.procedure_code,
            "diagnosis_codes": p.diagnosis_codes,
            "provider_name": p.provider_name,
            "submission_deadline": (p.submission_deadline.isoformat()
                                    if p.submission_deadline else None),
            "documents_submitted": len(p.documents),
            "decision": self.decision.value if self.decision else None,
            "findings": [f.to_dict() for f in self.findings],
            "fix_checklist": self.fix_checklist,
            "audit": self.audit,
        }


@dataclass
class CrewState:
    """Shared state passed between specialist crew roles."""
    as_of: date
    packets: list[Packet] = field(default_factory=list)
    results: list[PacketResult] = field(default_factory=list)
    roles_run: list[str] = field(default_factory=list)
    llm_status: str = "not requested"
    llm_explanation: str = ""

    @property
    def summary(self) -> dict:
        counts = {d.value: 0 for d in Decision}
        by_rule: dict[str, int] = {}
        for r in self.results:
            if r.decision:
                counts[r.decision.value] += 1
            for f in r.findings:
                by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1
        return {
            "as_of": self.as_of.isoformat(),
            "packets": len(self.results),
            "ready": counts[Decision.READY.value],
            "needs_fixes": counts[Decision.NEEDS_FIXES.value],
            "escalate_to_human": counts[Decision.ESCALATE_TO_HUMAN.value],
            "findings_by_rule": dict(sorted(by_rule.items())),
            "roles_run": self.roles_run,
        }
