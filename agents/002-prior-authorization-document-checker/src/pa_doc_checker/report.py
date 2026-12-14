"""Markdown + JSON packet-check reports (audit trail included)."""
from __future__ import annotations

import json

from .models import CrewState, Decision

ICON = {
    Decision.READY: "✅",
    Decision.NEEDS_FIXES: "🛠️",
    Decision.ESCALATE_TO_HUMAN: "🚨",
}


def to_json(state: CrewState) -> str:
    return json.dumps({
        "summary": state.summary,
        "llm_status": state.llm_status,
        "llm_explanation": state.llm_explanation,
        "packets": [r.to_dict() for r in state.results],
    }, indent=2)


def to_markdown(state: CrewState) -> str:
    s = state.summary
    out = [
        "# Prior-authorization document check report",
        "",
        f"**As of:** {s['as_of']} · **Crew:** {' → '.join(s['roles_run'])}",
        f"**LLM explainer:** {state.llm_status}",
        "",
        "## Batch summary",
        "",
        "| | Count |",
        "|---|---|",
        f"| Packets | {s['packets']} |",
        f"| ✅ READY (human still reviews) | {s['ready']} |",
        f"| 🛠️ NEEDS_FIXES | {s['needs_fixes']} |",
        f"| 🚨 ESCALATE_TO_HUMAN | {s['escalate_to_human']} |",
        "",
        "Findings by rule: "
        + (", ".join(f"{k}×{v}" for k, v in s["findings_by_rule"].items())
           or "none"),
        "",
        "> Document/workflow check only — not medical advice, not a "
        "coverage or approval decision. This agent submits nothing to any "
        "payer; a human reviews every packet before submission.",
        "",
        "## Decisions",
        "",
        "| Packet | Patient (pseudonym) | Payer | Procedure | Deadline | "
        "Decision | Rules |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in state.results:
        p = r.packet
        out.append(
            f"| {p.packet_id} | {p.patient_id} | {p.payer_id} | "
            f"{p.procedure_code or '—'} | "
            f"{p.submission_deadline or '—'} | "
            f"{ICON[r.decision]} {r.decision.value} | "
            f"{', '.join(f.rule_id for f in r.findings) or '—'} |")

    for r in state.results:
        if not r.findings:
            continue
        out += ["", f"### {ICON[r.decision]} {r.packet.packet_id} — "
                    f"{r.decision.value}", ""]
        for f in r.findings:
            out.append(f"- **{f.rule_id} [{f.severity.value}] {f.title}** "
                       f"({f.role}) — {f.detail}")
            if f.evidence or f.expected:
                out.append(f"  - evidence: `{f.evidence}` · "
                           f"expected: `{f.expected}`")
        if r.fix_checklist:
            out += ["", "**Fix checklist:**"]
            out += [f"- [ ] {item}" for item in r.fix_checklist]

    out += ["", "## Audit trail", ""]
    for r in state.results:
        out.append(f"**{r.packet.packet_id}** ({r.decision.value}): "
                   + " · ".join(f"{a['rule_id']} "
                                f"{'✓' if a['result'] == 'pass' else '✗'}"
                                for a in r.audit))

    if state.llm_explanation:
        out += ["", "## LLM explanation (advisory only)", "",
                state.llm_explanation]
    return "\n".join(out) + "\n"
