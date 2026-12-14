"""CLI: python -m code_reviewer.cli <file.py> [--format markdown|json] [--ollama]

Exit code 1 when a finding at/above --fail-on severity exists (CI gate),
0 otherwise, 2 on usage/IO errors.
"""
from __future__ import annotations

import argparse
import sys

from .graph import review_file
from .models import Severity
from .report import to_json, to_markdown


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="code-reviewer",
                                description="Multi-agent code reviewer (mock mode needs no key/model)")
    p.add_argument("file", help="Python file to review")
    p.add_argument("--format", choices=["markdown", "json"], default="markdown")
    p.add_argument("--ollama", action="store_true",
                   help="also ask a local Ollama model (qwen2.5-coder:7b) for comments")
    p.add_argument("--langgraph", action="store_true",
                   help="run the same nodes through real LangGraph (pip install langgraph)")
    p.add_argument("--fail-on", choices=[s.value for s in Severity], default="high",
                   help="exit 1 if any finding is at/above this severity (default: high)")
    p.add_argument("-o", "--output", help="write report to this path instead of stdout")
    args = p.parse_args(argv)

    try:
        if args.langgraph:
            from .langgraph_adapter import review_with_langgraph
            with open(args.file, encoding="utf-8", errors="replace") as fh:
                state = review_with_langgraph(fh.read(), filename=args.file)
        else:
            state = review_file(args.file, use_llm=args.ollama)
    except OSError as e:
        print(f"error: cannot read {args.file}: {e}", file=sys.stderr)
        return 2
    except ImportError:
        print("error: --langgraph needs `pip install langgraph`", file=sys.stderr)
        return 2

    text = to_json(state) if args.format == "json" else to_markdown(state)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {args.output} — {state.summary.get('total', 0)} findings, "
              f"verdict: {state.verdict}")
    else:
        print(text)
    threshold = Severity(args.fail_on).rank
    return 1 if any(f.severity.rank <= threshold for f in state.findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
