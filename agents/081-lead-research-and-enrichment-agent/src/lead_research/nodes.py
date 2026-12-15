"""Graph nodes: enrich -> verify -> score -> compliance -> route.

Each node is a plain ``state -> state`` function (LangGraph-shaped), so
the identical pipeline runs dependency-free here and on real LangGraph
via ``langgraph_adapter.py``. Every decision is deterministic: same
input, same scores, same routing. No node can contact a lead — there
is no sending/outreach tool surface anywhere in this package.
"""
from __future__ import annotations

import re
from datetime import date

from .models import (HARD_DISQUALIFY_RULES, NEEDS_DATA_RULES,
                     PERSONAL_EMAIL_DOMAINS, RULES, AuditEntry, Decision,
                     LeadResult, ResearchState, ScoreFactor)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
LEAD_CONFIDENCE = 0.6  # self-reported / CRM-entered fields
SENIORITY_TOKENS = ("vp", "vice president", "head", "director", "chief",
                    "cto", "cio", "ciso", "founder", "owner", "partner")
NO_CONSENT = {"", "none", "unknown", "n/a", "no", "missing"}


def _norm(value: str | None) -> str:
    return (value or "").strip().lower()


def _phrase_in(phrase: str, text: str) -> bool:
    """Word-boundary phrase match (so 'cto' does not match 'director')."""
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(phrase)
                          + r"(?![a-z0-9])", text))


def _by_domain(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for row in rows:
        domain = _norm(row.get("domain"))
        if domain:
            out.setdefault(domain, row)
    return out


# ---------------------------------------------------------------- enrich
def enrich_node(state: ResearchState) -> ResearchState:
    """Merge local enrichment sources with per-field provenance.

    Lead-supplied fields carry confidence 0.6; registry/tech rows carry
    their own. On disagreement the higher-confidence value wins and the
    conflict is flagged (LR009) — never silently overwritten.
    """
    registry = _by_domain(state.enrichment["company_registry"])
    tech = _by_domain(state.enrichment["tech_stack"])
    intent: dict[str, list[dict]] = {}
    for row in state.enrichment["intent_signals"]:
        intent.setdefault(_norm(row.get("domain")), []).append(row)

    for result in state.results:
        lead = result.lead
        domain = lead.company_domain or ""
        reg = registry.get(domain, {})
        conflicts: list[str] = []
        enriched: dict = {}
        provenance: dict = {}

        for field_name in ("industry", "employee_count", "region"):
            lead_val = getattr(lead, field_name)
            reg_val = reg.get(field_name)
            reg_conf = float(reg.get("confidence", 0.8)) if reg else 0.0
            if lead_val is not None and reg_val is not None:
                disagree = (
                    abs(lead_val - reg_val) > 0.5 * max(lead_val, reg_val)
                    if field_name == "employee_count"
                    else _norm(str(lead_val)) != _norm(str(reg_val)))
                if disagree:
                    conflicts.append(
                        f"{field_name}: lead={lead_val!r} vs "
                        f"registry={reg_val!r}")
                if reg_conf >= LEAD_CONFIDENCE:
                    enriched[field_name] = reg_val
                    provenance[field_name] = {
                        "source": "enrichment.company_registry",
                        "confidence": reg_conf}
                else:
                    enriched[field_name] = lead_val
                    provenance[field_name] = {
                        "source": "lead", "confidence": LEAD_CONFIDENCE}
            elif reg_val is not None:
                enriched[field_name] = reg_val
                provenance[field_name] = {
                    "source": "enrichment.company_registry",
                    "confidence": reg_conf}
            elif lead_val is not None:
                enriched[field_name] = lead_val
                provenance[field_name] = {
                    "source": "lead", "confidence": LEAD_CONFIDENCE}
            else:
                enriched[field_name] = None
                provenance[field_name] = {"source": None, "confidence": 0.0}

        tech_row = tech.get(domain, {})
        technologies = sorted({t.strip() for t in
                               tech_row.get("technologies", []) if t.strip()},
                              key=str.lower)
        enriched["technologies"] = technologies
        provenance["technologies"] = {
            "source": "enrichment.tech_stack" if tech_row else None,
            "confidence": float(tech_row.get("confidence", 0.8))
            if tech_row else 0.0}

        signals = []
        for row in intent.get(domain, []):
            observed = row.get("observed_at")
            signals.append({
                "signal": str(row.get("signal", "intent_signal")),
                "strength": float(row.get("strength", 0.0)),
                "observed_at": observed.isoformat()
                if isinstance(observed, date) else None,
                "age_days": (state.as_of - observed).days
                if isinstance(observed, date) and state.as_of else None,
            })
        signals.sort(key=lambda s: (s["observed_at"] or "", s["signal"]))
        enriched["intent_signals"] = signals
        provenance["intent_signals"] = {
            "source": "enrichment.intent_signals" if signals else None,
            "confidence": 0.8 if signals else 0.0}

        updated = [r["updated_at"] for r in (reg, tech_row)
                   if isinstance(r.get("updated_at"), date)]
        enriched["enrichment_updated_at"] = (
            max(updated).isoformat() if updated else None)
        enriched["has_enrichment"] = bool(reg or tech_row or signals)

        result.enriched = enriched
        result.provenance = provenance
        if conflicts:
            result.add("LR009",
                       "Enrichment sources disagree; higher-confidence "
                       "value used and flagged for reconciliation",
                       "; ".join(conflicts))
    state.nodes_run.append("enrich")
    return state


# ---------------------------------------------------------------- verify
def verify_node(state: ResearchState) -> ResearchState:
    """Data-quality checks: domain, email shape/match, staleness."""
    for result in state.results:
        lead = result.lead
        if not lead.company_domain:
            result.add("LR002", "No company domain to enrich or verify "
                                "against", "company_domain is null")
        email = _norm(lead.email)
        if not email or not EMAIL_RE.match(email):
            result.add("LR003", "Email address missing or malformed",
                       "email does not match name@domain.tld shape"
                       if email else "email is null")
        elif lead.company_domain:
            email_domain = email.rsplit("@", 1)[1]
            if (email_domain != lead.company_domain
                    and email_domain not in PERSONAL_EMAIL_DOMAINS):
                result.add("LR004",
                           "Email domain differs from company domain — "
                           "contact may not work there",
                           f"{email_domain} != {lead.company_domain}")
        updated = result.enriched.get("enrichment_updated_at")
        if updated and state.as_of and state.icp:
            age = (state.as_of - date.fromisoformat(updated)).days
            if age > state.icp.max_enrichment_age_days:
                result.add("LR008",
                           f"Newest enrichment is {age} days old "
                           f"(limit {state.icp.max_enrichment_age_days})",
                           f"enrichment_updated_at={updated}")
    state.nodes_run.append("verify")
    return state


# ----------------------------------------------------------------- score
def _recency_factor(age_days: int | None) -> float:
    if age_days is None or age_days < 0:
        return 0.0
    if age_days <= 14:
        return 1.0
    if age_days <= 30:
        return 0.8
    if age_days <= 60:
        return 0.5
    if age_days <= 90:
        return 0.3
    return 0.1


def _completeness(result: LeadResult) -> tuple[float, list[str]]:
    lead, enriched = result.lead, result.enriched
    checks = {
        "company_domain": bool(lead.company_domain),
        "email": bool(lead.email),
        "contact_title": bool(lead.contact_title),
        "industry": enriched.get("industry") is not None,
        "employee_count": enriched.get("employee_count") is not None,
        "region": enriched.get("region") is not None,
        "technologies": bool(enriched.get("technologies")),
        "intent_signals": bool(enriched.get("intent_signals")),
        "consent_basis": _norm(lead.consent_basis) not in NO_CONSENT,
    }
    missing = [k for k, ok in checks.items() if not ok]
    return (len(checks) - len(missing)) / len(checks), missing


def score_node(state: ResearchState) -> ResearchState:
    """Transparent weighted ICP-fit + intent score (0-100).

    Weights: industry 15, size 10, region 10, tech fit 20, title 20,
    intent 20, completeness 5. Unknown fields score 0 — fit is never
    assumed. Hard ICP mismatches (LR010-LR012) fire only on known
    values; unknowns surface via completeness (LR016) instead.
    """
    icp = state.icp
    assert icp is not None
    industries = {_norm(i) for i in icp.target_industries}
    regions = {_norm(r) for r in icp.regions}
    keywords = [_norm(k) for k in icp.tech_keywords]
    titles = [_norm(t) for t in icp.target_titles]

    for result in state.results:
        lead, enriched = result.lead, result.enriched
        factors: list[ScoreFactor] = []

        industry = enriched.get("industry")
        if industry is not None and _norm(industry) in industries:
            factors.append(ScoreFactor(
                "industry", 15, 15, f"{industry} is a target industry",
                result.provenance["industry"]["source"] or ""))
        else:
            factors.append(ScoreFactor(
                "industry", 0, 15,
                f"{industry!r} is not in target industries"
                if industry else "industry unknown",
                result.provenance["industry"]["source"] or ""))
            if industry is not None:
                result.add("LR010", "Industry outside the ICP",
                           f"industry={industry}")

        employees = enriched.get("employee_count")
        if employees is not None and icp.employee_min <= employees \
                <= icp.employee_max:
            factors.append(ScoreFactor(
                "size_band", 10, 10,
                f"{employees} employees inside "
                f"{icp.employee_min}-{icp.employee_max} band",
                result.provenance["employee_count"]["source"] or ""))
        else:
            factors.append(ScoreFactor(
                "size_band", 0, 10,
                f"{employees} employees outside "
                f"{icp.employee_min}-{icp.employee_max} band"
                if employees is not None else "employee count unknown",
                result.provenance["employee_count"]["source"] or ""))
            if employees is not None:
                result.add("LR011", "Employee count outside ICP band",
                           f"employee_count={employees}")

        region = enriched.get("region")
        if region is not None and _norm(region) in regions:
            factors.append(ScoreFactor(
                "region", 10, 10, f"{region} is a target region",
                result.provenance["region"]["source"] or ""))
        else:
            factors.append(ScoreFactor(
                "region", 0, 10,
                f"{region!r} is not a target region"
                if region else "region unknown",
                result.provenance["region"]["source"] or ""))
            if region is not None:
                result.add("LR012", "Region outside the ICP",
                           f"region={region}")

        techs = [_norm(t) for t in enriched.get("technologies", [])]
        matched = [k for k in keywords
                   if any(_phrase_in(k, t) or _phrase_in(t, k)
                          for t in techs)]
        tech_points = {0: 0, 1: 10, 2: 16}.get(len(matched), 20)
        factors.append(ScoreFactor(
            "tech_fit", tech_points, 20,
            f"matched tech keywords: {', '.join(matched) or 'none'}",
            "enrichment.tech_stack" if techs else ""))
        if not matched:
            result.add("LR013", "No ICP tech keyword in known stack",
                       f"technologies={enriched.get('technologies')}")

        title = _norm(lead.contact_title)
        if title and any(_phrase_in(t, title) for t in titles):
            factors.append(ScoreFactor(
                "title_relevance", 20, 20,
                f"title {lead.contact_title!r} matches target titles",
                "lead.contact_title"))
        elif title and any(_phrase_in(tok, title)
                           for tok in SENIORITY_TOKENS):
            factors.append(ScoreFactor(
                "title_relevance", 10, 20,
                f"title {lead.contact_title!r} is senior but not a "
                "target title", "lead.contact_title"))
            result.add("LR015", "Contact title not in target set",
                       f"contact_title={lead.contact_title}")
        else:
            factors.append(ScoreFactor(
                "title_relevance", 0, 20,
                f"title {lead.contact_title!r} is not a target title"
                if title else "contact title unknown",
                "lead.contact_title" if title else ""))
            result.add("LR015", "Contact title not in target set",
                       f"contact_title={lead.contact_title or 'unknown'}")

        signals = enriched.get("intent_signals", [])
        effective = max((s["strength"] * _recency_factor(s["age_days"])
                         for s in signals), default=0.0)
        factors.append(ScoreFactor(
            "intent", round(20 * effective, 2), 20,
            f"strongest recency-weighted intent = {effective:.2f} "
            f"from {len(signals)} signal(s)",
            "enrichment.intent_signals" if signals else ""))
        if effective < 0.35:
            result.add("LR014", "Weak or no recent intent signal",
                       f"effective_intent={effective:.2f}")

        completeness, missing = _completeness(result)
        confidences = [p["confidence"] for p in result.provenance.values()
                       if p["source"]]
        avg_conf = (sum(confidences) / len(confidences)
                    if confidences else 0.0)
        factors.append(ScoreFactor(
            "completeness", round(5 * completeness, 2), 5,
            f"{completeness:.0%} of key fields present; "
            f"avg source confidence {avg_conf:.2f}", ""))
        if completeness < 0.7 or avg_conf < 0.6:
            result.add("LR016",
                       "Too little verified data to route confidently",
                       f"completeness={completeness:.0%}, "
                       f"avg_confidence={avg_conf:.2f}, "
                       f"missing={', '.join(missing) or 'none'}")

        result.score_factors = factors
    state.nodes_run.append("score")
    return state


# ------------------------------------------------------------ compliance
def compliance_node(state: ResearchState) -> ResearchState:
    """Suppression, personal email, lawful basis, sensitive attributes.

    Compliance beats score: the route node checks LR006 before any
    score band, so a perfect-fit suppressed lead stays suppressed.
    """
    suppressed_domains, suppressed_emails = set(), set()
    for row in state.enrichment["suppression_list"]:
        if row.get("domain"):
            suppressed_domains.add(_norm(str(row["domain"])))
        if row.get("email"):
            suppressed_emails.add(_norm(str(row["email"])))

    for result in state.results:
        lead = result.lead
        email = _norm(lead.email)
        email_domain = email.rsplit("@", 1)[1] if "@" in email else ""
        if email_domain in PERSONAL_EMAIL_DOMAINS:
            result.add("LR005",
                       "Contact uses a personal email domain — business "
                       "contact details required",
                       f"email domain {email_domain} is a personal "
                       "provider")
        if (lead.company_domain in suppressed_domains
                or (email and email in suppressed_emails)):
            result.add("LR006",
                       "Lead is on the suppression / do-not-contact list",
                       "matched suppression_list by "
                       + ("email" if email in suppressed_emails
                          else "company domain"))
        if _norm(lead.consent_basis) in NO_CONSENT:
            result.add("LR007",
                       "No consent / lawful-basis flag recorded — "
                       "outreach basis is the operator's responsibility",
                       "consent_basis is missing")
        if lead.sensitive_fields_present:
            result.add("LR017",
                       "Sensitive attribute(s) present in the record; "
                       "excluded from scoring and briefing — inference "
                       "refused",
                       "fields: " + ", ".join(
                           lead.sensitive_fields_present)
                       + " (values not read)")
    state.nodes_run.append("compliance")
    return state


# ----------------------------------------------------------------- route
def _brief(result: LeadResult) -> dict:
    """Research brief for a qualified lead — grounded in provided data.

    Every talking point cites the source field it came from; nothing is
    invented. Draft only: a human approves any outreach.
    """
    lead, enriched = result.lead, result.enriched
    top = sorted((f for f in result.score_factors if f.points > 0),
                 key=lambda f: (-f.points, f.factor))[:3]
    why = [f"{f.factor}: {f.explanation} "
           f"[source: {f.source or 'derived'}]" for f in top]
    signals = [f"{s['signal']} (strength {s['strength']}, "
               f"{s['observed_at']}) "
               f"[source: enrichment.intent_signals]"
               for s in enriched.get("intent_signals", [])]
    talking_points = []
    if enriched.get("technologies"):
        talking_points.append(
            "Reference their known stack ("
            + ", ".join(enriched["technologies"])
            + ") and ask how it is scaling "
            "[source: enrichment.tech_stack.technologies]")
    if signals:
        talking_points.append(
            "Open on the recent intent signal rather than a cold pitch "
            "[source: enrichment.intent_signals]")
    if lead.contact_title:
        talking_points.append(
            f"Frame for a {lead.contact_title}: team-level outcomes, "
            "not features [source: lead.contact_title]")
    return {
        "lead_id": lead.lead_id,
        "company_name": lead.company_name,
        "score": result.score,
        "why_it_fits": why,
        "intent_signals": signals,
        "suggested_talking_points": talking_points,
        "note": "Draft research brief only — a human must review and "
                "approve any outreach. No message has been sent.",
    }


def route_node(state: ResearchState) -> ResearchState:
    """Coordinator: fix each decision, audit trail, brief, next step.

    Precedence: SUPPRESSED > NEEDS_DATA blockers > hard ICP
    disqualifiers > score bands (qualified / nurture / disqualified).
    """
    icp = state.icp
    assert icp is not None
    for result in state.results:
        rules = set(result.rule_ids)
        if "LR006" in rules:
            result.decision = Decision.SUPPRESSED_DO_NOT_CONTACT
        elif rules & NEEDS_DATA_RULES:
            result.decision = Decision.NEEDS_DATA
        elif rules & HARD_DISQUALIFY_RULES:
            result.decision = Decision.DISQUALIFIED
        elif result.score >= icp.min_score:
            result.decision = Decision.QUALIFIED_FOR_HUMAN_REVIEW
        elif result.score >= icp.nurture_score:
            result.decision = Decision.NURTURE
        else:
            result.decision = Decision.DISQUALIFIED

        if result.decision is Decision.QUALIFIED_FOR_HUMAN_REVIEW:
            result.brief = _brief(result)
            result.next_step = ("Human reviews the research brief and "
                                "decides whether/how to reach out. "
                                "Nothing is sent automatically.")
        elif result.decision is Decision.SUPPRESSED_DO_NOT_CONTACT:
            result.next_step = ("Do not contact. Suppression overrides "
                                f"the score ({result.score}).")
        elif result.decision is Decision.NURTURE:
            result.next_step = ("Keep in nurture; re-score when a new "
                                "intent signal or enrichment arrives.")
        elif result.decision is Decision.DISQUALIFIED:
            result.next_step = ("Archive as outside ICP / low fit; "
                                "revisit only if the ICP changes.")
        else:  # NEEDS_DATA — first blocker in rule order drives the step
            blockers = [f for f in result.findings
                        if f.rule_id in NEEDS_DATA_RULES]
            result.next_step = blockers[0].next_step if blockers else ""

        result.findings.sort(key=lambda f: f.rule_id)
        audit = []
        for rule_id in sorted(RULES):
            if rule_id in rules:
                audit.append(AuditEntry(rule_id, "fail"))
            elif rule_id == "LR004" and (
                    "LR002" in rules or "LR003" in rules
                    or "LR005" in rules):
                audit.append(AuditEntry(
                    rule_id, "skipped",
                    "needs a valid business email and company domain"))
            elif rule_id == "LR008" and not result.enriched.get(
                    "enrichment_updated_at"):
                audit.append(AuditEntry(rule_id, "skipped",
                                        "no dated enrichment records"))
            else:
                audit.append(AuditEntry(rule_id, "pass"))
        result.audit = audit
    state.nodes_run.append("route")
    return state
