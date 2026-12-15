"""Markdown / JSON reports. Contact names and email addresses are
deliberately never printed — lead ID, company, title, and domain are
enough for a human to find the record in their CRM."""
from __future__ import annotations

import json

from .models import Decision, ResearchState

ICONS = {
    Decision.QUALIFIED_FOR_HUMAN_REVIEW: "✅",
    Decision.NURTURE: "🌱",
    Decision.NEEDS_DATA: "🛠️",
    Decision.DISQUALIFIED: "⛔",
    Decision.SUPPRESSED_DO_NOT_CONTACT: "🚨",
}


def to_json(state: ResearchState) -> str:
    payload = {
        "agent": 81,
        "as_of": state.as_of.isoformat() if state.as_of else None,
        "summary": state.summary(),
        "nodes_run": state.nodes_run,
        "llm_status": state.llm_status,
        "llm_explanation": state.llm_explanation,
        "leads": [r.to_dict() for r in state.ranked()],
    }
    return json.dumps(payload, indent=2)


def to_markdown(state: ResearchState) -> str:
    summary = state.summary()
    counts = summary["decisions"]
    lines = [
        "# Lead Research & Enrichment Report",
        "",
        f"As of {state.as_of} · {summary['leads']} leads · deterministic "
        "ICP-fit + intent scoring · research/routing only — no outreach "
        "is sent by this agent.",
        "",
        "| Decision | Count |",
        "|---|---|",
    ]
    for decision in Decision:
        lines.append(f"| {ICONS[decision]} {decision.value} | "
                     f"{counts[decision.value]} |")
    lines += ["", "## Ranked leads", "",
              "| Lead | Company | Score | Decision | Rules |",
              "|---|---|---|---|---|"]
    for r in state.ranked():
        lines.append(
            f"| {r.lead.lead_id} | {r.lead.company_name} | {r.score} | "
            f"{ICONS[r.decision]} {r.decision.value} | "
            f"{', '.join(r.rule_ids) or '—'} |")

    for r in state.ranked():
        lead = r.lead
        lines += ["", f"## {lead.lead_id} — {lead.company_name} "
                      f"({lead.company_domain or 'no domain'})",
                  "",
                  f"**Decision:** {ICONS[r.decision]} {r.decision.value} "
                  f"· **Score:** {r.score}/100 · "
                  f"**Title:** {lead.contact_title or 'unknown'}",
                  "",
                  "| Factor | Points | Why | Source |",
                  "|---|---|---|---|"]
        for f in r.score_factors:
            lines.append(f"| {f.factor} | {f.points}/{f.max_points} | "
                         f"{f.explanation} | {f.source or '—'} |")
        if r.findings:
            lines += ["", "**Findings:**", ""]
            for finding in r.findings:
                lines.append(
                    f"- **{finding.rule_id} [{finding.severity.value}] "
                    f"{finding.title}** — {finding.detail}")
                if finding.evidence:
                    lines.append(f"  - evidence: `{finding.evidence}`")
                lines.append(f"  - next step: {finding.next_step}")
        else:
            lines += ["", "**Findings:** none."]
        if r.brief:
            lines += ["", "**Research brief (draft — human approves any "
                          "outreach):**", "", "Why it fits:"]
            lines += [f"- {w}" for w in r.brief["why_it_fits"]]
            if r.brief["intent_signals"]:
                lines.append("Intent signals:")
                lines += [f"- {s}" for s in r.brief["intent_signals"]]
            if r.brief["suggested_talking_points"]:
                lines.append("Suggested human talking points:")
                lines += [f"- {t}"
                          for t in r.brief["suggested_talking_points"]]
            lines.append(f"_{r.brief['note']}_")
        audit = " · ".join(
            f"{a.rule_id} {'✓' if a.status == 'pass' else '✗' if a.status == 'fail' else '–'}"
            for a in r.audit)
        lines += ["", f"**Next step:** {r.next_step}",
                  "", f"Audit trail: {audit}"]

    if state.llm_status != "not requested":
        lines += ["", "## LLM explanation (optional, post-decision)", "",
                  f"Status: {state.llm_status}"]
        if state.llm_explanation:
            lines += ["", state.llm_explanation]
    lines.append("")
    return "\n".join(lines)
