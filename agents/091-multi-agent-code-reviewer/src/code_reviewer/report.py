"""Render a ReviewState as structured JSON or a human-readable markdown report."""
from __future__ import annotations

import json

from .models import ReviewState

ICON = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵", "info": "⚪"}


def to_json(state: ReviewState) -> str:
    return json.dumps({
        "file": state.filename,
        "verdict": state.verdict,
        "summary": state.summary,
        "agents_run": state.trace,
        "llm_status": state.llm_status,
        "llm_comments": state.llm_comments,
        "findings": [f.to_dict() for f in state.findings],
    }, indent=2)


def to_markdown(state: ReviewState) -> str:
    s = state.summary.get("by_severity", {})
    lines = [
        f"# Code review: `{state.filename}`",
        "",
        f"**Verdict:** {state.verdict}",
        "",
        f"**Agents run:** {' → '.join(state.trace)}",
        f"**LLM reviewer:** {state.llm_status}",
        "",
        "| Severity | Count |",
        "|---|---|",
        *[f"| {ICON[k]} {k} | {s.get(k, 0)} |" for k in
          ("critical", "high", "medium", "low", "info")],
        "",
        "## Findings",
        "",
    ]
    if not state.findings:
        lines.append("No findings. ✅")
    for f in state.findings:
        lines += [
            f"### {ICON[f.severity.value]} [{f.severity.value.upper()}] {f.title} "
            f"— line {f.line} (`{f.rule_id}`, {f.category}, via {f.reviewer})",
            "",
            f.message,
            "",
            f"```python\n{f.snippet}\n```" if f.snippet else "",
            f"**Fix:** {f.suggestion}",
            "",
        ]
    if state.llm_comments:
        lines += ["## LLM reviewer comments (open-source model)", "", state.llm_comments, ""]
    return "\n".join(lines)
