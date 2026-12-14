"""Run eval cases against the agent (today pinned for reproducibility).
Usage: PYTHONPATH=src python3 evals/run_evals.py   (exit 1 on any failure)
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from support_agent.agent import SupportAgent  # noqa: E402

cases = json.loads((Path(__file__).parent / "eval_cases.json").read_text())
failures = 0
for case in cases:
    reply = SupportAgent(today=date(2026, 12, 13)).handle(case["message"])
    problems = []
    if reply.intent != case["expected_intent"]:
        problems.append(f"intent {reply.intent} != {case['expected_intent']}")
    for needle in case["must_contain"]:
        if needle.lower() not in reply.text.lower():
            problems.append(f"missing {needle!r}")
    for needle in case["must_not_contain"]:
        if needle.lower() in reply.text.lower():
            problems.append(f"forbidden {needle!r} present")
    status = "PASS" if not problems else "FAIL " + "; ".join(problems)
    failures += bool(problems)
    print(f"{case['id']} [{status}] {case['message'][:70]}")
print(f"\n{len(cases) - failures}/{len(cases)} eval cases passed")
raise SystemExit(1 if failures else 0)
