"""CLI: research and route a lead batch JSON file.

Exit code: 1 if any lead is SUPPRESSED_DO_NOT_CONTACT or carries a
compliance-critical finding (LR006/LR007/LR017), else 0. Use --strict
to also fail on NEEDS_DATA / DISQUALIFIED. Exit 2 on malformed input
or when --langgraph is requested without the package installed.
Output is a research brief + routing recommendation for human review;
this agent never sends outreach.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .data import load_dataset
from .graph import research
from .models import COMPLIANCE_CRITICAL_RULES, Decision
from .report import to_json, to_markdown

DEFAULT_DATASET = Path(__file__).resolve().parents[2] / "samples" / "leads.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lead-research",
        description="Agent #81: lead research & enrichment "
                    "(ICP scoring, compliance gates, audit trail; "
                    "human approves any outreach)")
    parser.add_argument("dataset", nargs="?", default=str(DEFAULT_DATASET),
                        help="lead batch JSON (default: samples/leads.json)")
    parser.add_argument("--format", choices=["md", "json"], default="md")
    parser.add_argument("-o", "--output", help="write report to this file")
    parser.add_argument("--langgraph", action="store_true",
                        help="run the identical nodes on real LangGraph")
    parser.add_argument("--ollama", action="store_true",
                        help="add plain-language explanations via local "
                             "Ollama (llama3.1:8b); cannot change "
                             "scores or decisions")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on NEEDS_DATA / DISQUALIFIED as well")
    args = parser.parse_args(argv)

    try:
        raw = load_dataset(args.dataset)
        if args.langgraph:
            from .langgraph_adapter import research_with_langgraph
            try:
                state = research_with_langgraph(raw,
                                                use_ollama=args.ollama)
            except ImportError:
                print("error: --langgraph needs the langgraph package: "
                      "pip install -r requirements.txt", file=sys.stderr)
                return 2
        else:
            state = research(raw, use_ollama=args.ollama)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    report = to_json(state) if args.format == "json" else to_markdown(state)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(report)

    decisions = {r.decision for r in state.results}
    critical = any(f.rule_id in COMPLIANCE_CRITICAL_RULES
                   for r in state.results for f in r.findings)
    if Decision.SUPPRESSED_DO_NOT_CONTACT in decisions or critical:
        return 1
    if args.strict and decisions & {Decision.NEEDS_DATA,
                                    Decision.DISQUALIFIED}:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
