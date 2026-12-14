"""CLI: reconcile an AP batch JSON file.

Exit code: 1 if any invoice ESCALATEs (fraud/duplicate signal), else 0.
Use --strict to also fail on HOLD. Decisions are recommendations only.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .data import load_dataset
from .graph import reconcile
from .models import Decision
from .report import to_json, to_markdown

DEFAULT_DATASET = Path(__file__).resolve().parents[2] / "samples" / "ap_batch.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="invoice-recon",
        description="Agent #11: invoice-to-payment reconciliation "
                    "(3-way match, duplicate/fraud signals, audit trail)")
    parser.add_argument("dataset", nargs="?", default=str(DEFAULT_DATASET),
                        help="AP batch JSON (default: samples/ap_batch.json)")
    parser.add_argument("--format", choices=["md", "json"], default="md")
    parser.add_argument("-o", "--output", help="write report to this file")
    parser.add_argument("--langgraph", action="store_true",
                        help="run the identical nodes on real LangGraph")
    parser.add_argument("--ollama", action="store_true",
                        help="add plain-language explanations via local Ollama "
                             "(llama3.1:8b); cannot change decisions")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on HOLD as well as ESCALATE")
    args = parser.parse_args(argv)

    raw = load_dataset(args.dataset)
    if args.langgraph:
        from .langgraph_adapter import reconcile_with_langgraph
        state = reconcile_with_langgraph(raw, use_ollama=args.ollama)
    else:
        state = reconcile(raw, use_ollama=args.ollama)

    report = to_json(state) if args.format == "json" else to_markdown(state)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(report)

    decisions = {r.decision for r in state.results}
    if Decision.ESCALATE in decisions:
        return 1
    if args.strict and Decision.HOLD in decisions:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
