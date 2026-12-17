"""Markdown + JSON reports. Drafts only — nothing is dispatched,
sent to a tenant, or paid by this agent."""
from __future__ import annotations

import json

from .models import BANDS, Decision, TicketResult, TriageState

DECISION_ICONS = {
    Decision.EMERGENCY_ESCALATE: "🚨",
    Decision.DUPLICATE_OF_OPEN: "♻️",
    Decision.NEEDS_INFO: "🛠️",
    Decision.ROUTE_TO_PROPERTY_MANAGER: "🏢",
    Decision.VENDOR_CALLBACK: "↩️",
    Decision.ROOT_CAUSE_REVIEW: "🔍",
    Decision.DISPATCH_RECOMMENDED: "🚐",
    Decision.SCHEDULE_RECOMMENDED: "🗓️",
}


def _result_dict(r: TicketResult) -> dict:
    t = r.ticket
    return {
        "ticket_id": t.ticket_id,
        "unit": t.unit,
        "trade": r.trade,
        "category": r.category,
        "decision": r.decision.value if r.decision else None,
        "priority_band": r.band,
        "priority_label": BANDS[r.band][0],
        "sla_target_hours": BANDS[r.band][1],
        "score": r.score,
        "score_breakdown": [
            {"factor": f.name, "points": f.points,
             "max_points": f.max_points, "why": f.why}
            for f in r.score_factors],
        "age_hours": round(r.age_hours, 2),
        "hazards": r.hazards,
        "duplicate_of": r.duplicate_of,
        "cost_approval_required": r.cost_approval_required,
        "human_approval_required": True,
        "findings": [
            {"rule_id": f.rule_id, "title": f.title,
             "severity": f.severity, "role": f.role,
             "evidence": f.evidence, "next_step": f.next_step}
            for f in r.findings],
        "audit_trail": [
            {"rule_id": a.rule_id, "role": a.role, "status": a.status,
             "note": a.note} for a in r.audit],
        "tenant_message_draft": r.tenant_message_draft,
        "work_order_draft": r.work_order_draft,
        "next_step": r.next_step,
    }


def to_json(state: TriageState) -> str:
    payload = {
        "agent": 33,
        "reference_time": state.reference_time.isoformat()
        if state.reference_time else None,
        "summary": state.summary(),
        "roles_run": state.roles_run,
        "transcript": state.transcript,
        "redacted_field_count": state.redacted_field_count,
        "llm_status": state.llm_status,
        "llm_explanation": state.llm_explanation,
        "tickets": [_result_dict(r) for r in state.ranked()],
        "note": "Recommendations and drafts only — no vendor was "
                "dispatched, no tenant was messaged, and no spend "
                "was authorised by this agent.",
    }
    return json.dumps(payload, indent=2) + "\n"


def to_markdown(state: TriageState) -> str:
    ref = state.reference_time.date().isoformat() \
        if state.reference_time else "?"
    lines = [
        "# Tenant Maintenance Triage Report",
        "",
        f"Reference time {ref} · {len(state.results)} tickets · "
        "deterministic AG2-style role conversation · recommendations "
        "and drafts only — nothing dispatched, sent, or paid.",
        "",
        "| Decision | Count |",
        "|---|---|",
    ]
    counts = state.summary()["decisions"]
    for decision in Decision:
        if decision.value in counts:
            lines.append(f"| {DECISION_ICONS[decision]} "
                         f"{decision.value} | "
                         f"{counts[decision.value]} |")
    lines += ["", "## Conversation transcript", ""]
    for entry in state.transcript:
        lines.append(f"- **{entry['role']}**: {entry['message']}")
    lines += ["", "## Ranked tickets", "",
              "| Ticket | Unit | Trade | Band | Score | Decision | "
              "Rules |",
              "|---|---|---|---|---|---|---|"]
    for r in state.ranked():
        lines.append(
            f"| {r.ticket.ticket_id} | {r.ticket.unit or '—'} | "
            f"{r.trade or '—'} | {r.band} | {r.score:g} | "
            f"{DECISION_ICONS[r.decision]} {r.decision.value} | "
            f"{', '.join(r.rule_ids) or '—'} |")
    for r in state.ranked():
        t = r.ticket
        lines += [
            "",
            f"## {t.ticket_id} — unit {t.unit or '(missing)'}",
            "",
            f"**Decision:** {DECISION_ICONS[r.decision]} "
            f"{r.decision.value} · **Band:** {r.band} "
            f"({BANDS[r.band][0]}, SLA target "
            f"{BANDS[r.band][1]}h) · **Score:** {r.score:g}/100 · "
            f"**Trade:** {r.trade or 'unclassified'} · "
            f"**Category:** {r.category}",
            "",
            "| Factor | Points | Why |",
            "|---|---|---|",
        ]
        for f in r.score_factors:
            lines.append(f"| {f.name} | {f.points:g}/"
                         f"{f.max_points:g} | {f.why} |")
        lines.append("")
        if r.findings:
            lines.append("**Findings:**")
            for f in r.findings:
                lines.append(f"- **{f.rule_id} [{f.severity}] "
                             f"{f.title}** ({f.role})")
                lines.append(f"  - evidence: `{f.evidence}`")
                lines.append(f"  - next step: {f.next_step}")
        else:
            lines.append("**Findings:** none.")
        audit = " · ".join(
            f"{a.rule_id} "
            f"{'✓' if a.status == 'pass' else '✗' if a.status == 'fail' else '–'}"
            for a in r.audit)
        lines += [
            "",
            f"**Audit trail:** {audit}",
            "",
            "**Draft tenant update (human reviews before sending):**",
            "",
            f"> {r.tenant_message_draft}",
            "",
            "**Draft work order (not dispatched):**",
            "",
            f"- scope: {r.work_order_draft['scope']}",
            "- access: " + "; ".join(
                r.work_order_draft["access_notes"]),
            f"- photos: {r.work_order_draft['photo_count']} · "
            f"estimate: "
            f"{r.work_order_draft['estimated_cost_usd']} · "
            f"cost approval required: "
            f"{r.work_order_draft['cost_approval_required']} · "
            "human approval required: True",
            "",
            f"**Next step:** {r.next_step}",
        ]
    if state.llm_status != "not requested":
        lines += ["", "## LLM explanation (optional, post-decision)",
                  "", f"Status: {state.llm_status}"]
        if state.llm_explanation:
            lines += ["", state.llm_explanation]
    lines.append("")
    return "\n".join(lines)
