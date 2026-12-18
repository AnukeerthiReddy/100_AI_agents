"""Tests for Agent #77. Stdlib unittest; eval cases run as tests too."""
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from meeting_actions.cli import main, process  # noqa: E402
from meeting_actions.data import load_meetings, normalise_meeting, scrub  # noqa: E402
from meeting_actions.extract import parse_due  # noqa: E402
from meeting_actions.ollama_client import narrate, narrator_prompt  # noqa: E402
from meeting_actions.report import render_json, render_markdown  # noqa: E402

ATT = [{"name": "Maya Chen"}, {"name": "Priya Nair"}, {"name": "Sam Ortiz"}]


def run(lines, attendees=ATT, open_actions=None, when="2026-12-17"):
    meeting = normalise_meeting({
        "id": "T-1", "title": "Test", "date": when, "attendees": attendees,
        "existing_open_actions": open_actions or [],
        "transcript": [{"speaker": s, "text": t} for s, t in lines]}, 0)
    return process([meeting])[0]


class TestDates(unittest.TestCase):
    def test_weekday_tomorrow_and_eod(self):
        thu = date(2026, 12, 17)
        self.assertEqual(parse_due("Friday", thu), ("2026-12-18", None))
        self.assertEqual(parse_due("next Friday", thu), ("2026-12-25", None))
        self.assertEqual(parse_due("tomorrow", thu), ("2026-12-18", None))
        self.assertEqual(parse_due("EOD Monday", thu), ("2026-12-21", None))
        self.assertEqual(parse_due("in 3 days", thu), ("2026-12-20", None))

    def test_vague_never_guessed(self):
        for raw in ("soon", "ASAP", "next week", "sometime"):
            iso, problem = parse_due(raw, date(2026, 12, 17))
            self.assertIsNone(iso, raw)
            self.assertEqual(problem, "vague", raw)

    def test_month_day_and_year_rollover(self):
        self.assertEqual(parse_due("Dec 22", date(2026, 12, 17))[0], "2026-12-22")
        self.assertEqual(parse_due("Jan 5", date(2026, 12, 17))[0], "2027-01-05")
        self.assertEqual(parse_due("2026-12-31", date(2026, 12, 17))[0], "2026-12-31")


class TestExtractionAndRules(unittest.TestCase):
    def test_ready_action(self):
        r = run([("Priya Nair", "I will send the rollout plan by Friday.")])
        a = r.actions[0]
        self.assertEqual((a.status, a.owner, a.due_date, a.rule_ids),
                         ("READY_TO_TRACK", "Priya Nair", "2026-12-18", []))
        self.assertEqual(r.readiness_score, 100)

    def test_request_is_not_a_commitment(self):
        r = run([("Maya Chen", "Sam, can you review the vendor contract by Monday?")])
        self.assertEqual(r.actions[0].status, "NEEDS_CONFIRMATION")
        self.assertEqual(r.actions[0].owner, "Sam Ortiz")

    def test_missing_owner_and_date(self):
        r = run([("Maya Chen", "TODO: fix the login redirect bug.")])
        self.assertEqual(r.actions[0].rule_ids, ["MA001", "MA002"])
        self.assertIsNone(r.draft_tracker_rows[0]["owner"])  # never invented

    def test_collective_and_unknown_and_ambiguous_owners(self):
        r = run([("Maya Chen", "We need to book the customer interviews by Wednesday.")])
        self.assertIn("MA011", r.actions[0].rule_ids)
        r = run([("Priya Nair", "Alex will draft the questionnaire by Friday.")])
        self.assertIn("MA004", r.actions[0].rule_ids)
        r = run([("Maya Chen", "Sam will send the weekly report by Friday.")],
                attendees=[{"name": "Maya Chen"}, {"name": "Sam Ortiz"},
                           {"name": "Sam Reed"}])
        self.assertIn("MA004", r.actions[0].rule_ids)
        self.assertIsNone(r.actions[0].owner)

    def test_duplicate_blocked_hedged(self):
        r = run([("Priya Nair", "I will send the rollout plan by Friday.")],
                open_actions=[{"id": "OPEN-7",
                               "text": "Send the rollout plan to stakeholders"}])
        self.assertEqual(r.actions[0].status, "DUPLICATE_OF_OPEN")
        r = run([("Sam Ortiz", "I will update the pricing page by Dec 22."),
                 ("Maya Chen", "We are blocked by the vendor security review "
                               "for the pricing page update.")])
        self.assertEqual(r.actions[0].status, "BLOCKED")
        r = run([("Sam Ortiz", "I will maybe look into it soon.")])
        self.assertEqual(set(r.actions[0].rule_ids), {"MA003", "MA007", "MA015"})

    def test_decisions_and_questions(self):
        r = run([("Maya Chen", "We decided to go with the phased rollout, "
                               "and Priya will communicate the plan."),
                 ("Maya Chen", "Actually, let's not do the phased rollout yet."),
                 ("Maya Chen", "Open question: should we charge for the beta?")])
        kinds = [(i.kind, i.status) for i in r.items]
        self.assertEqual(kinds, [("decision", "READY_TO_TRACK"),
                                 ("decision", "NEEDS_CONFIRMATION"),
                                 ("question", "NEEDS_OWNER")])
        self.assertIn("MA006", r.items[1].rule_ids)
        self.assertIn("MA010", r.items[2].rule_ids)

    def test_sample_covers_all_15_rules(self):
        results = process(load_meetings(ROOT / "samples" / "meetings.json"))
        fired = {rid for r in results for i in r.items for rid in i.rule_ids}
        self.assertEqual(fired, {f"MA{n:03d}" for n in range(1, 16)})
        self.assertEqual(results[1].readiness_score, 100)


class TestPrivacyAndGuardrails(unittest.TestCase):
    def test_scrub_and_whitelist(self):
        clean, n = scrub("mail ops@example.com or 555-123-4567, password is hunter2")
        self.assertNotIn("ops@example.com", clean)
        self.assertNotIn("hunter2", clean)
        self.assertEqual(n, 3)
        meeting = normalise_meeting({
            "id": "T", "title": "T", "date": "2026-12-17",
            "attendees": [{"name": "Maya Chen", "email": "maya@example.com"}],
            "transcript": [{"speaker": "Maya Chen",
                            "text": "I will send the plan by Friday.",
                            "private_note": "drop me"}],
            "internal_notes": "drop me too"}, 0)
        blob = json.dumps(meeting)
        self.assertNotIn("maya@example.com", blob)
        self.assertNotIn("drop me", blob)
        self.assertGreaterEqual(meeting["redaction_count"], 3)

    def test_no_send_or_assign_surface(self):
        src = ROOT / "src" / "meeting_actions"
        for path in src.glob("*.py"):
            text = path.read_text()
            self.assertIsNone(
                re.search(r"def\s+(send|assign|create_ticket|post_message|notify)\w*\s*\(",
                          text), path.name)
            if path.name != "ollama_client.py":
                self.assertNotIn("urllib", text, path.name)
                self.assertNotIn("smtp", text.lower(), path.name)

    def test_drafts_are_marked_draft(self):
        r = run([("Priya Nair", "I will send the rollout plan by Friday.")])
        self.assertIn("DRAFT", r.draft_follow_up)
        self.assertTrue(r.draft_tracker_rows[0]["human_approval_required"])
        self.assertIn("not created", r.draft_tracker_rows[0]["state"])

    def test_narrator_sees_no_transcript_and_skips_gracefully(self):
        r = run([("Priya Nair", "I will send the secret rollout plan by Friday.")])
        self.assertNotIn("secret rollout", narrator_prompt([r]))
        out = narrate([r], host="http://localhost:9", timeout=1.0)
        self.assertIn("skipped", out)


class TestCliAndReports(unittest.TestCase):
    def test_cli_exit_codes(self):
        self.assertEqual(main([str(ROOT / "samples" / "meetings.json"),
                               "-o", "/tmp/agent77-report.md"]), 1)
        self.assertEqual(main(["/nonexistent.json"]), 2)
        self.assertEqual(main([str(ROOT / "samples" / "meetings.json"),
                               "--pydantic-ai", "-o", "/tmp/agent77-report.md"])
                         in (1, 2), True)  # 2 without optional dep, 1/2 with no Ollama

    def test_reports_render(self):
        results = process(load_meetings(ROOT / "samples" / "meetings.json"))
        md = render_markdown(results)
        self.assertIn("Readiness", md)
        payload = json.loads(render_json(results))
        self.assertTrue(payload["human_approval_required"])
        self.assertEqual(len(payload["meetings"]), 2)

    def test_malformed_input_rejected(self):
        with self.assertRaises(ValueError):
            normalise_meeting({"id": "X", "date": "17/12/2026",
                               "transcript": [{"speaker": "A", "text": "hi"}]}, 0)
        with self.assertRaises(ValueError):
            normalise_meeting({"id": "X", "date": "2026-12-17", "transcript": []}, 0)


class TestPydanticAiAdapter(unittest.TestCase):
    def test_adapter_with_test_model(self):
        try:
            import pydantic_ai  # noqa: F401
            from pydantic_ai.models.test import TestModel
        except ImportError:
            self.skipTest("pydantic-ai not installed (optional dependency)")
        from meeting_actions.pydantic_ai_adapter import run_pydantic_ai
        from meeting_actions.rules import validate

        meeting = normalise_meeting({
            "id": "T-9", "title": "T", "date": "2026-12-17", "attendees": ATT,
            "transcript": [{"speaker": "Maya Chen", "text": "Plan discussed."}]}, 0)
        model = TestModel(custom_output_args={"items": [
            {"kind": "action", "text": "Send the rollout plan",
             "owner": "Priya Nair", "due_date": "2026-12-18", "due_raw": "Friday"},
            {"kind": "action", "text": "Invented task by a stranger",
             "owner": "Alex Stranger", "due_date": None, "due_raw": "soon"},
        ]})
        items = validate(meeting, run_pydantic_ai(meeting, model=model))
        # Even a clean LLM proposal needs human confirmation...
        self.assertEqual(items[0].status, "NEEDS_CONFIRMATION")
        self.assertEqual(items[0].source, "llm-proposal")
        # ...and an invented owner is caught by the same rules.
        self.assertIn("MA004", items[1].rule_ids)
        self.assertIn("MA003", items[1].rule_ids)


class TestEvals(unittest.TestCase):
    def test_eval_cases(self):
        cases = json.loads((ROOT / "evals" / "eval_cases.json").read_text())
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            with self.subTest(case=case["name"]):
                meeting = normalise_meeting(case["meeting"], 0)
                result = process([meeting])[0]
                exp = case["expect"]
                matches = [i for i in result.items if i.kind == exp["kind"]]
                item = matches[exp["index"]]
                self.assertEqual(item.status, exp["status"])
                for rid in exp["rule_ids"]:
                    self.assertIn(rid, item.rule_ids)
                for rid in exp["absent_rule_ids"]:
                    self.assertNotIn(rid, item.rule_ids)
                if "owner" in exp:
                    self.assertEqual(item.owner, exp["owner"])
                if "due_date" in exp:
                    self.assertEqual(item.due_date, exp["due_date"])


if __name__ == "__main__":
    unittest.main()
