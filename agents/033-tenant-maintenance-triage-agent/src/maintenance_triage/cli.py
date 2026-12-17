"""CLI: triage a maintenance-ticket batch JSON file.

Exit code: 1 if any ticket is EMERGENCY_ESCALATE or carries a
critical finding (MT004), else 0. Use --strict to also fail on
NEEDS_INFO / DUPLICATE_OF_OPEN. Exit 2 on malformed input or when
--ag2 is requested without the package installed. Output is
recommendations + drafts for human approval; this agent never
dispatches a vendor, messages a tenant, or authorises spend.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .conversation import triage
from .data import load_dataset
from .models import CRITICAL_RULES, Decision
from .report import to_json, to_markdown

DEFAULT_DATASET = Path(__file__).resolve().parents[2] / "samples" \
    / "tickets.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="maintenance-triage",
        description="Agent #33: tenant maintenance triage "
                    "(AG2-style roles, deterministic rules, audit "
                    "trail; human approves any dispatch/spend)")
    parser.add_argument("dataset", nargs="?",
                        default=str(DEFAULT_DATASET),
                        help="ticket batch JSON "
                             "(default: samples/tickets.json)")
    parser.add_argument("--format", choices=["md", "json"],
                        default="md")
    parser.add_argument("-o", "--output",
                        help="write report to this file")
    parser.add_argument("--ag2", action="store_true",
                        help="run the identical roles on real AG2 "
                             "(AutoGen)")
    parser.add_argument("--ollama", action="store_true",
                        help="add plain-language explanations via "
                             "local Ollama (mistral:7b); cannot "
                             "change scores or decisions")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on NEEDS_INFO / "
                             "DUPLICATE_OF_OPEN as well")
    args = parser.parse_args(argv)

    try:
        raw = load_dataset(args.dataset)
        if args.ag2:
            from .ag2_adapter import triage_with_ag2
            try:
                state = triage_with_ag2(raw, use_ollama=args.ollama)
            except ImportError:
                print("error: --ag2 needs the ag2 package: "
                      "pip install ag2", file=sys.stderr)
                return 2
        else:
            state = triage(raw, use_ollama=args.ollama)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    report = to_json(state) if args.format == "json" \
        else to_markdown(state)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(report)

    decisions = {r.decision for r in state.results}
    critical = any(f.rule_id in CRITICAL_RULES
                   for r in state.results for f in r.findings)
    if Decision.EMERGENCY_ESCALATE in decisions or critical:
        return 1
    if args.strict and decisions & {Decision.NEEDS_INFO,
                                    Decision.DUPLICATE_OF_OPEN}:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
