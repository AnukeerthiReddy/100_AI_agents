"""CLI: check a batch of prior-authorization packets (JSON).

Exit code: 1 if any packet ESCALATEs to a human, else 0.
Use --strict to also fail on NEEDS_FIXES. The agent submits nothing to
any payer; READY still requires human review before submission.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .crew import check_packets
from .data import load_dataset
from .models import Decision
from .report import to_json, to_markdown

DEFAULT_DATASET = (Path(__file__).resolve().parents[2]
                   / "samples" / "pa_packets.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pa-doc-checker",
        description="Agent #2: prior-authorization document checker "
                    "(CrewAI crew, deterministic rules, audit trail)")
    parser.add_argument("dataset", nargs="?", default=str(DEFAULT_DATASET),
                        help="packet batch JSON (default: samples/pa_packets.json)")
    parser.add_argument("--format", choices=["md", "json"], default="md")
    parser.add_argument("-o", "--output", help="write report to this file")
    parser.add_argument("--crewai", action="store_true",
                        help="narrate findings with a real CrewAI crew "
                             "(needs crewai + local Ollama qwen2.5:7b); "
                             "decisions stay deterministic")
    parser.add_argument("--ollama", action="store_true",
                        help="add plain-language explanations via local "
                             "Ollama (qwen2.5:7b); cannot change decisions")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on NEEDS_FIXES as well as ESCALATE")
    args = parser.parse_args(argv)

    raw = load_dataset(args.dataset)
    if args.crewai:
        from .crewai_adapter import check_with_crewai
        try:
            state = check_with_crewai(raw)
        except RuntimeError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
    else:
        state = check_packets(raw, use_ollama=args.ollama)

    report = to_json(state) if args.format == "json" else to_markdown(state)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(report)

    decisions = {r.decision for r in state.results}
    if Decision.ESCALATE_TO_HUMAN in decisions:
        return 1
    if args.strict and Decision.NEEDS_FIXES in decisions:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
