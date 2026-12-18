"""CLI: python -m meeting_actions.cli samples/meetings.json [--format json]

Exit codes: 0 = every action READY_TO_TRACK; 1 = some action needs an
owner/date/confirmation (or, with --strict, any finding at all);
2 = malformed input or a requested optional integration is unavailable.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .data import load_meetings
from .extract import Extractor
from .models import ACTION, READY_TO_TRACK, MeetingResult
from .report import render_json, render_markdown
from .rules import build_result, validate


def process(meetings: list[dict], use_pydantic_ai: bool = False) -> list[MeetingResult]:
    results = []
    for meeting in meetings:
        if use_pydantic_ai:
            from .pydantic_ai_adapter import run_pydantic_ai

            items = run_pydantic_ai(meeting)
        else:
            items = Extractor(meeting).run()
        validate(meeting, items)
        results.append(build_result(meeting, items))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Agent #77: meeting transcript -> decisions & action items (drafts only)")
    parser.add_argument("input", help="JSON file: meeting, list, or {\"meetings\": [...]}")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    parser.add_argument("-o", "--output", help="write report here instead of stdout")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 on any finding, not just unready actions")
    parser.add_argument("--ollama", action="store_true",
                        help="add a local phi4-mini narrator summary (text only)")
    parser.add_argument("--pydantic-ai", action="store_true",
                        help="extract via Pydantic AI + local Ollama phi4-mini "
                             "(proposals still pass MA001-MA015; needs pip install)")
    args = parser.parse_args(argv)

    try:
        meetings = load_meetings(args.input)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.pydantic_ai:
        try:
            import pydantic_ai  # noqa: F401
        except ImportError:
            print("error: --pydantic-ai needs the optional dependency: "
                  "pip install 'pydantic-ai-slim[openai]'", file=sys.stderr)
            return 2

    try:
        results = process(meetings, use_pydantic_ai=args.pydantic_ai)
    except Exception as exc:  # e.g. Ollama unreachable in pydantic-ai mode
        print(f"error: extraction failed: {exc}", file=sys.stderr)
        return 2

    narrator = None
    if args.ollama:
        from .ollama_client import narrate

        narrator = narrate(results)

    report = render_json(results, narrator) if args.format == "json" \
        else render_markdown(results, narrator)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
    else:
        print(report, end="")

    unready = any(i.kind == ACTION and i.status != READY_TO_TRACK
                  for r in results for i in r.items)
    any_finding = any(i.findings for r in results for i in r.items)
    return 1 if unready or (args.strict and any_finding) else 0


if __name__ == "__main__":
    raise SystemExit(main())
