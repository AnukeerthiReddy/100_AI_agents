"""Specialist crew roles — deterministic checks, one role per concern.

CrewAI-style crew (see crewai_adapter.py for the real-framework wiring):

  1. intake_completeness_checker   PA001 missing doc · PA009 duplicate ·
                                   PA015 future-dated document
  2. code_documentation_matcher    PA004 procedure code · PA005 diagnosis
                                   codes · PA007 patient-ID mismatch ·
                                   PA012 procedure not on payer checklist
  3. payer_requirements_auditor    PA002 stale · PA003 expired · PA006
                                   unsigned · PA008 justification gaps ·
                                   PA013 provider NPI · PA016 payer/member
  4. packet_coordinator            PA010 deadline passed · PA011 deadline
                                   urgent · PA014 direct identifiers in
                                   notes · final decision + fix checklist

Every rule is a pure function of the packet + checklist + as_of date.
No model participates in any decision. Findings carry evidence, the
checklist expectation, and a concrete human fix step. Direct identifiers
found by PA014 are redacted from evidence — never echoed into a report.
"""
from __future__ import annotations

import re
from datetime import timedelta

from .models import (CrewState, Decision, Finding, Packet, PacketResult,
                     Severity)

ROLE_INTAKE = "Intake & Completeness Checker"
ROLE_MATCHER = "Code & Documentation Matcher"
ROLE_AUDITOR = "Payer-Requirements Auditor"
ROLE_COORDINATOR = "Packet Coordinator"

# CPT: 5 digits (Category III ends in T, e.g. 1234T). HCPCS: letter + 4 digits.
PROCEDURE_RE = re.compile(r"^(\d{5}|\d{4}T|[A-Z]\d{4})$")
# ICD-10-CM shape: letter, 2 digits, optional . + up to 4 alphanumerics.
DIAGNOSIS_RE = re.compile(r"^[A-TV-Z][0-9][0-9AB](\.[0-9A-TV-Z]{1,4})?$")
NPI_RE = re.compile(r"^\d{10}$")

IDENTIFIER_PATTERNS = [
    ("SSN-like number", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("email address", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("phone-like number", re.compile(r"\b\d{3}[-.]\d{3}[-.]\d{4}\b")),
]

URGENT_WINDOW_DAYS = 3

ALL_RULES = [f"PA{n:03d}" for n in range(1, 17)]


def _record(result: PacketResult, rule_id: str, role: str,
            finding: Finding | None) -> None:
    """Append the audit entry (pass or fail) and the finding, if any."""
    result.audit.append({
        "rule_id": rule_id,
        "role": role,
        "result": "fail" if finding else "pass",
    })
    if finding:
        finding.role = role
        result.findings.append(finding)


def _docs_of(packet: Packet, doc_type: str):
    return [d for d in packet.documents if d.doc_type == doc_type]


# ---------------------------------------------------------------- role 1
def intake_completeness_checker(state: CrewState) -> CrewState:
    for result in state.results:
        p, req = result.packet, result.packet.requirements

        # PA001 — required documents present
        missing = []
        if req:
            missing = [r.doc_type for r in req.required_documents
                       if not _docs_of(p, r.doc_type)]
        _record(result, "PA001", ROLE_INTAKE, Finding(
            "PA001", Severity.MAJOR, "Required document missing",
            "The payer checklist requires documents that are not in the "
            "packet; submitting now invites an administrative denial.",
            evidence=f"missing: {', '.join(missing)}",
            expected="all required document types present",
            fix=f"Obtain and attach: {', '.join(missing)}.",
        ) if missing else None)

        # PA009 — duplicate documents (same hash, or same type+date+patient)
        seen: dict[tuple, str] = {}
        dupes: list[str] = []
        for d in p.documents:
            key = (("hash", d.content_hash) if d.content_hash
                   else ("meta", d.doc_type, d.document_date.isoformat(),
                         d.patient_id))
            if key in seen:
                dupes.append(f"{d.doc_id} duplicates {seen[key]} ({d.doc_type})")
            else:
                seen[key] = d.doc_id
        _record(result, "PA009", ROLE_INTAKE, Finding(
            "PA009", Severity.WARNING, "Duplicate document in packet",
            "The same document appears more than once; duplicates slow "
            "payer review and can mask a missing distinct document.",
            evidence="; ".join(dupes),
            expected="each document included once",
            fix="Remove the duplicate copy/copies before submission.",
        ) if dupes else None)

        # PA015 — future-dated documents
        future = [d for d in p.documents if d.document_date > state.as_of]
        _record(result, "PA015", ROLE_INTAKE, Finding(
            "PA015", Severity.MAJOR, "Future-dated document",
            "A document is dated after the check date — a data-entry error "
            "or a document that does not exist yet.",
            evidence="; ".join(f"{d.doc_id} ({d.doc_type}) dated "
                                f"{d.document_date}" for d in future),
            expected=f"document dates on or before {state.as_of}",
            fix="Correct the document date or replace with the actual "
                "signed document.",
        ) if future else None)

    state.roles_run.append(ROLE_INTAKE)
    return state


# ---------------------------------------------------------------- role 2
def code_documentation_matcher(state: CrewState) -> CrewState:
    for result in state.results:
        p, req = result.packet, result.packet.requirements

        # PA004 — procedure code present and well-formed (CPT/HCPCS shape)
        proc_ok = bool(p.procedure_code) and bool(
            PROCEDURE_RE.match(p.procedure_code))
        _record(result, "PA004", ROLE_MATCHER, Finding(
            "PA004", Severity.MAJOR, "Procedure code missing or malformed",
            "No valid CPT/HCPCS-shaped procedure code on the packet; the "
            "payer cannot process a request without one. (Format check "
            "only — code selection is a human/coder decision.)",
            evidence=f"procedure_code: {p.procedure_code or '(empty)'}",
            expected="CPT (5 digits / 4 digits+T) or HCPCS (letter+4 digits)",
            fix="Have coding confirm and enter the procedure code.",
        ) if not proc_ok else None)

        # PA005 — diagnosis codes present and ICD-10-shaped
        bad_dx = [c for c in p.diagnosis_codes if not DIAGNOSIS_RE.match(c)]
        dx_problem = (not p.diagnosis_codes) or bool(bad_dx)
        _record(result, "PA005", ROLE_MATCHER, Finding(
            "PA005", Severity.MAJOR, "Diagnosis code missing or malformed",
            "Diagnosis codes are absent or not ICD-10-shaped; most payers "
            "reject the packet outright. (Format check only — this agent "
            "never judges whether a diagnosis is correct.)",
            evidence=("no diagnosis codes" if not p.diagnosis_codes
                      else f"malformed: {', '.join(bad_dx)}"),
            expected="at least one ICD-10-shaped code, e.g. M54.50",
            fix="Have coding confirm and enter valid ICD-10 diagnosis "
                "code(s).",
        ) if dx_problem else None)

        # PA007 — patient pseudonym consistent across every document
        mismatched = [d for d in p.documents
                      if d.patient_id and d.patient_id != p.patient_id]
        _record(result, "PA007", ROLE_MATCHER, Finding(
            "PA007", Severity.CRITICAL, "Patient ID mismatch across documents",
            "A document in the packet belongs to a different patient ID "
            "than the packet — wrong-patient submission and privacy risk. "
            "Stop and verify by hand.",
            evidence="; ".join(f"{d.doc_id} ({d.doc_type}) patient "
                                f"{d.patient_id} != packet {p.patient_id}"
                                for d in mismatched),
            expected=f"every document patient_id = {p.patient_id}",
            fix="Quarantine the packet; a human must verify each document "
                "belongs to this patient before anything is submitted.",
        ) if mismatched else None)

        # PA012 — procedure on the payer checklist's covered-code list
        not_covered = bool(
            req and req.covered_procedure_codes and proc_ok
            and p.procedure_code not in req.covered_procedure_codes)
        _record(result, "PA012", ROLE_MATCHER, Finding(
            "PA012", Severity.CRITICAL,
            "Procedure not on payer checklist covered codes",
            "The procedure code is not in the checklist's covered-code "
            "list. This is not a coverage determination — the checklist "
            "may be stale or the code may need a different pathway — so a "
            "human must verify before submission.",
            evidence=f"procedure {p.procedure_code} not in "
                     f"{req.covered_procedure_codes if req else []}",
            expected="procedure code present in payer checklist, or a "
                     "documented exception pathway",
            fix="Verify current payer policy / correct code with coding "
                "and the payer; do not submit until resolved.",
        ) if not_covered else None)

    state.roles_run.append(ROLE_MATCHER)
    return state


# ---------------------------------------------------------------- role 3
def payer_requirements_auditor(state: CrewState) -> CrewState:
    for result in state.results:
        p, req = result.packet, result.packet.requirements

        # PA002 — stale required documents (newest copy older than allowed)
        stale = []
        if req:
            for r in req.required_documents:
                if r.max_age_days is None:
                    continue
                docs = _docs_of(p, r.doc_type)
                if not docs:
                    continue  # PA001 already covers absence
                newest = max(d.document_date for d in docs)
                age = (state.as_of - newest).days
                if age > r.max_age_days:
                    stale.append(f"{r.doc_type}: newest {newest} "
                                 f"({age}d old, max {r.max_age_days}d)")
        _record(result, "PA002", ROLE_AUDITOR, Finding(
            "PA002", Severity.MAJOR, "Required document is stale",
            "The most recent copy of a required document is older than "
            "the payer's freshness window.",
            evidence="; ".join(stale),
            expected="required documents within payer max-age window",
            fix="Obtain a current version of the stale document(s).",
        ) if stale else None)

        # PA003 — expired documents (explicit expiry date passed)
        expired = [d for d in p.documents
                   if d.expires_on and d.expires_on < state.as_of]
        _record(result, "PA003", ROLE_AUDITOR, Finding(
            "PA003", Severity.MAJOR, "Expired document in packet",
            "A document's expiry date has passed (e.g. consent or "
            "eligibility verification).",
            evidence="; ".join(f"{d.doc_id} ({d.doc_type}) expired "
                                f"{d.expires_on}" for d in expired),
            expected=f"expiry on or after {state.as_of}",
            fix="Renew/replace the expired document(s).",
        ) if expired else None)

        # PA006 — required signatures present (any copy signed satisfies)
        unsigned = []
        if req:
            for r in req.required_documents:
                if not r.requires_signature:
                    continue
                docs = _docs_of(p, r.doc_type)
                if docs and not any(d.signed for d in docs):
                    unsigned.append(r.doc_type)
        _record(result, "PA006", ROLE_AUDITOR, Finding(
            "PA006", Severity.MAJOR, "Required signature missing",
            "A document type the payer requires to be signed has no signed "
            "copy in the packet.",
            evidence=f"unsigned: {', '.join(unsigned)}",
            expected="signed copy of each signature-required document",
            fix=f"Route for signature: {', '.join(unsigned)}.",
        ) if unsigned else None)

        # PA008 — clinical-justification elements required by the checklist
        missing_elements = []
        if req:
            present = set(p.justification_elements_present)
            missing_elements = [e for e in req.required_justification_elements
                                if e not in present]
        _record(result, "PA008", ROLE_AUDITOR, Finding(
            "PA008", Severity.MAJOR,
            "Clinical-justification element missing",
            "The payer checklist requires justification elements that are "
            "not documented in the packet. (Presence check only — whether "
            "the justification is clinically sufficient is for the "
            "treating provider and payer reviewer, not this agent.)",
            evidence=f"missing elements: {', '.join(missing_elements)}",
            expected="all checklist justification elements documented",
            fix="Ask the provider to document: "
                f"{', '.join(missing_elements)}.",
        ) if missing_elements else None)

        # PA013 — provider NPI present and 10-digit shaped
        npi_ok = bool(NPI_RE.match(p.provider_npi))
        _record(result, "PA013", ROLE_AUDITOR, Finding(
            "PA013", Severity.MAJOR, "Provider NPI missing or malformed",
            "The ordering/rendering provider NPI is absent or not 10 "
            "digits; payers reject packets without a valid NPI.",
            evidence=f"npi: {p.provider_npi or '(empty)'}",
            expected="10-digit NPI",
            fix="Confirm the provider's NPI from credentialing records "
                "and enter it.",
        ) if not npi_ok else None)

        # PA016 — payer checklist resolvable, payer match, member ID present
        pa016 = None
        if req is None:
            pa016 = Finding(
                "PA016", Severity.CRITICAL, "No payer checklist found",
                "No requirements checklist is available for this payer, "
                "so completeness cannot be verified. Never guess a "
                "payer's requirements.",
                evidence=f"payer_id {p.payer_id} has no checklist",
                expected="a current checklist for the packet's payer",
                fix="Load the payer's current PA requirements checklist, "
                    "then re-check.",
            )
        elif req.payer_id != p.payer_id:
            pa016 = Finding(
                "PA016", Severity.CRITICAL, "Checklist payer mismatch",
                "The attached requirements checklist belongs to a "
                "different payer than the packet.",
                evidence=f"packet payer {p.payer_id} != checklist payer "
                         f"{req.payer_id}",
                expected="checklist payer = packet payer",
                fix="Attach the correct payer's checklist and re-check.",
            )
        elif not p.member_id:
            pa016 = Finding(
                "PA016", Severity.MAJOR, "Member ID missing",
                "No member/subscriber ID on the packet; the payer cannot "
                "match the request to a member.",
                evidence="member_id: (empty)",
                expected="member ID present (pseudonymized in this system)",
                fix="Add the member ID from the eligibility record.",
            )
        _record(result, "PA016", ROLE_AUDITOR, pa016)

    state.roles_run.append(ROLE_AUDITOR)
    return state


# ---------------------------------------------------------------- role 4
def packet_coordinator(state: CrewState) -> CrewState:
    for result in state.results:
        p = result.packet
        deadline = p.submission_deadline

        # PA010 — submission deadline already passed
        passed = deadline is not None and deadline < state.as_of
        _record(result, "PA010", ROLE_COORDINATOR, Finding(
            "PA010", Severity.CRITICAL, "Submission deadline passed",
            "The payer submission deadline has passed; a human must "
            "decide on late-submission / appeal options — do not just "
            "submit and hope.",
            evidence=f"deadline {deadline} < as_of {state.as_of}",
            expected=f"submission on or before {deadline}",
            fix="Escalate to the PA team lead for late-submission options.",
        ) if passed else None)

        # PA011 — deadline urgent (within the urgent window, not passed)
        urgent = (deadline is not None and not passed
                  and deadline <= state.as_of + timedelta(days=URGENT_WINDOW_DAYS))
        _record(result, "PA011", ROLE_COORDINATOR, Finding(
            "PA011", Severity.WARNING, "Submission deadline urgent",
            f"Deadline is within {URGENT_WINDOW_DAYS} days; prioritize "
            "this packet so fixes don't push it past the deadline.",
            evidence=f"deadline {deadline}, as_of {state.as_of}",
            expected="submission comfortably before the deadline",
            fix="Expedite: complete fixes and human review today.",
        ) if urgent else None)

        # PA014 — direct identifiers in the note excerpt (privacy guardrail)
        found = [label for label, rx in IDENTIFIER_PATTERNS
                 if rx.search(p.note_excerpt or "")]
        _record(result, "PA014", ROLE_COORDINATOR, Finding(
            "PA014", Severity.CRITICAL,
            "Direct identifier in note excerpt",
            "The note excerpt contains a direct-identifier pattern "
            "(redacted here). This system works on pseudonyms only — "
            "remove identifiers before the packet moves anywhere.",
            evidence=f"found: {', '.join(found)} (values redacted)",
            expected="pseudonymized notes, no direct identifiers",
            fix="Redact the identifier(s), re-extract the excerpt, and "
                "follow your PHI-incident procedure if this left the "
                "secure environment.",
        ) if found else None)

        # Decision: critical > major > (warnings only = still READY)
        severities = {f.severity for f in result.findings}
        if Severity.CRITICAL in severities:
            result.decision = Decision.ESCALATE_TO_HUMAN
        elif Severity.MAJOR in severities:
            result.decision = Decision.NEEDS_FIXES
        else:
            result.decision = Decision.READY
        result.audit.append({
            "rule_id": "DECISION",
            "role": ROLE_COORDINATOR,
            "result": "pass",
            "decision": result.decision.value,
        })

    state.roles_run.append(ROLE_COORDINATOR)
    return state


CREW_ROLES = [
    (ROLE_INTAKE, intake_completeness_checker,
     "Verify every payer-required document is present, unique, and "
     "not future-dated."),
    (ROLE_MATCHER, code_documentation_matcher,
     "Match procedure/diagnosis codes and patient identity across the "
     "packet against the payer checklist."),
    (ROLE_AUDITOR, payer_requirements_auditor,
     "Audit freshness, expiry, signatures, justification elements, "
     "provider NPI, and payer/member identity against the checklist."),
    (ROLE_COORDINATOR, packet_coordinator,
     "Watch deadlines and privacy, then issue READY / NEEDS_FIXES / "
     "ESCALATE_TO_HUMAN with a fix checklist."),
]
