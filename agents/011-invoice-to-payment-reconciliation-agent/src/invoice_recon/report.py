"""Markdown + JSON reconciliation reports (audit trail included)."""
from __future__ import annotations

import json

from .models import Decision, ReconState

ICON = {Decision.PAY: "✅", Decision.HOLD: "⏸️", Decision.ESCALATE: "🚨"}


def to_json(state: ReconState) -> str:
    return json.dumps({
        "summary": state.summary,
        "llm_status": state.llm_status,
        "llm_explanation": state.llm_explanation,
        "invoices": [r.to_dict() for r in state.results],
    }, indent=2)


def to_markdown(state: ReconState) -> str:
    s = state.summary
    out = [
        "# Invoice reconciliation report",
        "",
        f"**Pipeline:** {' → '.join(s['nodes_run'])}",
        f"**LLM explainer:** {state.llm_status}",
        "",
        "## Batch summary",
        "",
        "| | Count | Amount |",
        "|---|---|---|",
        f"| Invoices | {s['invoices']} | {s['total_invoiced']} |",
        f"| ✅ PAY (recommend) | {s['pay']} | {s['recommended_to_pay']} |",
        f"| ⏸️ HOLD | {s['hold']} | {s['held_amount']} |",
        f"| 🚨 ESCALATE | {s['escalate']} | {s['escalated_amount']} |",
        "",
        "Exceptions by rule: "
        + (", ".join(f"{k}×{v}" for k, v in s["exceptions_by_rule"].items())
           or "none"),
        "",
        "> Recommendation only — this agent has no payment-execution tool. "
        "A human approves every payment.",
        "",
        "## Decisions",
        "",
        "| Invoice | Vendor | PO | Total | Expected | Decision | Rules |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in state.results:
        inv = r.invoice
        out.append(
            f"| {inv.invoice_id} ({inv.invoice_number}) | {inv.vendor_id} | "
            f"{inv.po_id or '—'} | {inv.currency} {inv.total} | "
            f"{r.expected_total if r.expected_total is not None else '—'} | "
            f"{ICON[r.decision]} {r.decision.value} | "
            f"{', '.join(f.rule_id for f in r.findings) or '—'} |")

    for r in state.results:
        if not r.findings:
            continue
        inv = r.invoice
        out += ["", f"### {ICON[r.decision]} {inv.invoice_id} — {r.decision.value}",
                ""]
        for f in r.findings:
            out.append(f"- **{f.rule_id} [{f.severity.value}] {f.title}** — {f.detail}")
            if f.expected or f.actual:
                out.append(f"  - expected: `{f.expected}` · actual: `{f.actual}`")

    out += ["", "## Audit trail", ""]
    for r in state.results:
        out.append(f"**{r.invoice.invoice_id}** ({r.decision.value}): "
                   + " · ".join(f"{a['rule_id']} {'✓' if a['result'] == 'pass' else '✗'}"
                                 for a in r.audit))

    if state.llm_explanation:
        out += ["", "## LLM explanation (advisory only)", "",
                state.llm_explanation]
    return "\n".join(out) + "\n"
