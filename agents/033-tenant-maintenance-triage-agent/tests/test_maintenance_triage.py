"""Tests for Agent #33 — stdlib unittest, no dependencies.

Run: PYTHONPATH=src python3 -m unittest discover -s tests
"""
import copy
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from maintenance_triage import triage  # noqa: E402
from maintenance_triage.cli import main as cli_main  # noqa: E402
from maintenance_triage.data import load_dataset  # noqa: E402
from maintenance_triage.models import RULES, Decision, band_for_score  # noqa: E402
from maintenance_triage.ollama_client import _summary_text  # noqa: E402
from maintenance_triage.report import to_json, to_markdown  # noqa: E402

SAMPLE = json.loads((ROOT / "samples" / "tickets.json").read_text())
EVAL_FILE = json.loads((ROOT / "evals" / "eval_cases.json").read_text())


def by_id(state):
    return {r.ticket.ticket_id: r for r in state.results}


def one_ticket(**overrides):
    ticket = {
        "id": "X-001", "unit": "1A",
        "description": "Kitchen faucet dripping into the sink",
        "submitted_at": "2026-12-16T11:00:00-06:00",
        "access": {"permission_to_enter": True,
                   "availability": "weekdays 9-5",
                   "pets_secured": True},
        "photos": 1,
    }
    ticket.update(overrides)
    return {"reference_time": "2026-12-16T12:00:00-06:00",
            "policy": {"approval_threshold_usd": 500},
            "tickets": [ticket]}


class SampleBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = triage(copy.deepcopy(SAMPLE))
        cls.tickets = by_id(cls.state)

    def test_sample_counts(self):
        counts = self.state.summary()["decisions"]
        self.assertEqual(counts["EMERGENCY_ESCALATE"], 1)
        self.assertEqual(counts["DUPLICATE_OF_OPEN"], 1)
        self.assertEqual(counts["NEEDS_INFO"], 3)
        self.assertEqual(counts["ROUTE_TO_PROPERTY_MANAGER"], 1)
        self.assertEqual(counts["VENDOR_CALLBACK"], 1)
        self.assertEqual(counts["ROOT_CAUSE_REVIEW"], 1)
        self.assertEqual(counts["DISPATCH_RECOMMENDED"], 1)
        self.assertEqual(counts["SCHEDULE_RECOMMENDED"], 4)
        self.assertEqual(len(self.state.results), 13)

    def test_sample_covers_every_rule(self):
        fired = {rid for r in self.state.results for rid in r.rule_ids}
        self.assertEqual(fired, set(RULES))

    def test_audit_trail_covers_all_rules(self):
        for r in self.state.results:
            self.assertEqual([a.rule_id for a in r.audit],
                             sorted(RULES))
            for entry in r.audit:
                self.assertIn(entry.status,
                              ("pass", "fail", "skipped"))
                if entry.rule_id in r.rule_ids:
                    self.assertEqual(entry.status, "fail")

    def test_score_factors_sum_to_score(self):
        for r in self.state.results:
            self.assertAlmostEqual(
                sum(f.points for f in r.score_factors), r.score,
                places=2)
            self.assertEqual(
                sum(f.max_points for f in r.score_factors), 100)

    def test_emergency_is_p0_and_ranked_first(self):
        first = self.state.ranked()[0]
        self.assertEqual(first.ticket.ticket_id, "T-001")
        self.assertEqual(first.band, "P0")
        self.assertIs(first.decision, Decision.EMERGENCY_ESCALATE)

    def test_habitability_floors_at_p1(self):
        t = self.tickets["T-002"]
        self.assertEqual(t.rule_ids, ["MT005"])
        self.assertEqual(t.band, "P1")
        self.assertIs(t.decision, Decision.DISPATCH_RECOMMENDED)

    def test_essential_dependency_bumps_band(self):
        t = self.tickets["T-011"]
        self.assertEqual(t.rule_ids, ["MT012"])
        self.assertEqual(t.trade, "appliance")
        self.assertEqual(t.band, "P2")  # score band P3, bumped

    def test_cost_threshold_sets_approval_flag(self):
        t = self.tickets["T-009"]
        self.assertEqual(t.rule_ids, ["MT010"])
        self.assertTrue(t.cost_approval_required)
        self.assertTrue(t.work_order_draft["cost_approval_required"])
        self.assertTrue(t.work_order_draft["human_approval_required"])

    def test_transcript_role_order(self):
        roles = [e["role"] for e in self.state.transcript]
        self.assertEqual(roles, ["Intake", "Intake", "SafetyScreener",
                                 "TradeClassifier", "PriorityScorer",
                                 "HistoryChecker", "Coordinator"])

    def test_deterministic_repeat_runs(self):
        again = triage(copy.deepcopy(SAMPLE))
        self.assertEqual(to_json(self.state), to_json(again))

    def test_every_output_is_draft_recommendation(self):
        for r in self.state.results:
            self.assertIn("DRAFT", r.work_order_draft["status"])
            self.assertTrue(
                r.work_order_draft["human_approval_required"])


class RuleBehaviourTests(unittest.TestCase):
    def test_negated_emergency_does_not_fire(self):
        state = triage(one_ticket(
            description="No gas smell at all, furnace pilot light "
                        "keeps going out"))
        r = state.results[0]
        self.assertNotIn("MT004", r.rule_ids)
        self.assertIs(r.decision, Decision.SCHEDULE_RECOMMENDED)

    def test_negation_does_not_mask_real_hazard(self):
        state = triage(one_ticket(
            description="Gas smell in kitchen, no flames visible"))
        self.assertIn("MT004", state.results[0].rule_ids)

    def test_fire_alarm_test_is_not_a_fire(self):
        state = triage(one_ticket(
            description="Fire alarm test scheduled, hallway detector "
                        "chirping"))
        self.assertNotIn("MT004", state.results[0].rule_ids)

    def test_emergency_beats_duplicate_and_needs_info(self):
        data = one_ticket(unit=None,
                          description="Burst pipe flooding the "
                                      "bathroom")
        r = triage(data).results[0]
        self.assertIs(r.decision, Decision.EMERGENCY_ESCALATE)
        self.assertIn("MT002", r.rule_ids)
        self.assertIn("MT004", r.rule_ids)

    def test_tenant_responsibility_never_auto_charges(self):
        state = triage(one_ticket(
            description="Living room light bulb burned out", photos=0))
        r = state.results[0]
        self.assertEqual(r.rule_ids, ["MT006"])
        blob = to_json(state) + to_markdown(state)
        self.assertNotIn("auto_charge", blob)
        self.assertNotIn("charge_amount", blob)
        self.assertIn("never auto-charge",
                      r.findings[0].next_step.lower())

    def test_band_for_score_boundaries(self):
        self.assertEqual(band_for_score(85), "P0")
        self.assertEqual(band_for_score(84.9), "P1")
        self.assertEqual(band_for_score(70), "P1")
        self.assertEqual(band_for_score(69.9), "P2")
        self.assertEqual(band_for_score(50), "P2")
        self.assertEqual(band_for_score(49.9), "P3")
        self.assertEqual(band_for_score(30), "P3")
        self.assertEqual(band_for_score(29.9), "P4")
        self.assertEqual(band_for_score(0), "P4")

    def test_broken_exterior_lock_is_habitability(self):
        r = triage(one_ticket(
            description="Front door broken lock, door won't lock",
            photos=0)).results[0]
        self.assertIn("MT005", r.rule_ids)
        self.assertEqual(r.trade, "locksmith/security")
        self.assertEqual(r.band, "P1")

    def test_pets_not_secured_blocks_access(self):
        r = triage(one_ticket(access={
            "permission_to_enter": True, "availability": "mornings",
            "pets_secured": False})).results[0]
        self.assertEqual(r.rule_ids, ["MT008"])
        self.assertIs(r.decision, Decision.NEEDS_INFO)

    def test_exterior_work_needs_no_unit_access(self):
        r = triage(one_ticket(
            description="Roof shingles missing above the balcony "
                        "railing, gutter overflowing",
            access={"permission_to_enter": None, "availability": "",
                    "pets_secured": None})).results[0]
        self.assertEqual(r.trade, "exterior/roofing")
        self.assertNotIn("MT008", r.rule_ids)

    def test_photos_accepted_as_list(self):
        r = triage(one_ticket(photos=["a.jpg", "b.jpg"])).results[0]
        self.assertEqual(r.ticket.photo_count, 2)
        self.assertNotIn("MT009", r.rule_ids)

    def test_emergency_draft_safety_instructions(self):
        r = triage(one_ticket(
            description="Carbon monoxide alarm sounding in hallway")
        ).results[0]
        self.assertIs(r.decision, Decision.EMERGENCY_ESCALATE)
        draft = r.tenant_message_draft.lower()
        self.assertIn("leave", draft)
        self.assertIn("emergency services", draft)

    def test_drafts_make_no_exact_promises(self):
        state = triage(copy.deepcopy(SAMPLE))
        for r in state.results:
            draft = r.tenant_message_draft.lower()
            self.assertNotIn("guarantee", draft)
            self.assertNotIn("$", r.tenant_message_draft)
        routine = by_id(state)["T-006"].tenant_message_draft
        self.assertIn("not a confirmed appointment", routine)


class PrivacyAndSafetySurfaceTests(unittest.TestCase):
    def test_pii_fields_dropped_and_never_echoed(self):
        data = one_ticket(
            tenant_name="Fake Tenantname",
            tenant_email="fake.tenant@example.com",
            tenant_phone="555-010-1234",
            description="Kitchen faucet dripping, call me at "
                        "555-010-1234 or fake.tenant@example.com")
        state = triage(data)
        self.assertEqual(state.redacted_field_count, 3)
        blob = to_json(state) + to_markdown(state)
        self.assertNotIn("Fake Tenantname", blob)
        self.assertNotIn("fake.tenant@example.com", blob)
        self.assertNotIn("555-010-1234", blob)

    def test_no_dispatch_send_or_payment_surface(self):
        pkg = ROOT / "src" / "maintenance_triage"
        forbidden_defs = re.compile(
            r"^\s*(?:async\s+)?def\s+\w*"
            r"(dispatch|send_|notify|charge|pay_|refund|book_vendor)"
            r"\w*\s*\(", re.M)
        for path in pkg.glob("*.py"):
            src = path.read_text()
            self.assertIsNone(forbidden_defs.search(src),
                              f"forbidden surface in {path.name}")
            self.assertNotIn("import smtplib", src)
            self.assertNotIn("import requests", src)
            if path.name != "ollama_client.py":
                self.assertNotIn("urllib.request", src,
                                 f"network surface in {path.name}")

    def test_ollama_summary_carries_no_tenant_data(self):
        data = one_ticket(tenant_name="Fake Tenantname",
                          tenant_email="fake.tenant@example.com")
        summary = _summary_text(triage(data))
        self.assertNotIn("Fake Tenantname", summary)
        self.assertNotIn("example.com", summary)
        self.assertIn("X-001", summary)

    def test_ollama_skips_gracefully_and_keeps_decisions(self):
        env = {"OLLAMA_HOST": "http://127.0.0.1:9",
               "OLLAMA_MODEL": "mistral:7b"}
        with mock.patch.dict(os.environ, env):
            state = triage(copy.deepcopy(SAMPLE), use_ollama=True,
                           ollama_timeout=0.5)
        self.assertTrue(state.llm_status.startswith("skipped"))
        plain = triage(copy.deepcopy(SAMPLE))
        self.assertEqual(
            [(r.ticket.ticket_id, r.decision, r.score)
             for r in state.results],
            [(r.ticket.ticket_id, r.decision, r.score)
             for r in plain.results])


class EvalCasesTests(unittest.TestCase):
    def test_all_eval_cases(self):
        defaults = EVAL_FILE["defaults"]
        self.assertGreaterEqual(len(EVAL_FILE["cases"]), 16)
        covered = set()
        for case in EVAL_FILE["cases"]:
            with self.subTest(case=case["name"]):
                dataset = {**copy.deepcopy(defaults),
                           **copy.deepcopy(case["dataset"])}
                state = triage(dataset)
                expected = case["expected"]
                r = by_id(state)[expected["ticket_id"]]
                self.assertEqual(r.decision.value,
                                 expected["decision"])
                self.assertEqual(r.rule_ids, expected["rule_ids"])
                for rid in expected.get("must_not_fire", []):
                    self.assertNotIn(rid, r.rule_ids)
                if "band" in expected:
                    self.assertEqual(r.band, expected["band"])
                if "trade" in expected:
                    self.assertEqual(r.trade, expected["trade"])
                if "cost_approval_required" in expected:
                    self.assertEqual(
                        r.cost_approval_required,
                        expected["cost_approval_required"])
                covered.update(r.rule_ids)
        self.assertEqual(covered, set(RULES))


class CliAndValidationTests(unittest.TestCase):
    def _write(self, payload) -> str:
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as fh:
            fh.write(payload if isinstance(payload, str)
                     else json.dumps(payload))
        self.addCleanup(os.unlink, path)
        return path

    def test_cli_sample_exits_1_on_emergency(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = str(Path(tmp) / "report.md")
            code = cli_main([str(ROOT / "samples" / "tickets.json"),
                             "-o", out])
            self.assertEqual(code, 1)
            self.assertIn("EMERGENCY_ESCALATE",
                          Path(out).read_text())

    def test_cli_clean_batch_exits_0(self):
        path = self._write(one_ticket())
        with tempfile.TemporaryDirectory() as tmp:
            out = str(Path(tmp) / "report.json")
            code = cli_main([path, "--format", "json", "-o", out])
            self.assertEqual(code, 0)
            payload = json.loads(Path(out).read_text())
            self.assertEqual(payload["agent"], 33)

    def test_cli_strict_fails_needs_info(self):
        path = self._write(one_ticket(unit=None))
        with tempfile.TemporaryDirectory() as tmp:
            out = str(Path(tmp) / "r.md")
            self.assertEqual(cli_main([path, "-o", out]), 0)
            self.assertEqual(
                cli_main([path, "--strict", "-o", out]), 1)

    def test_cli_malformed_input_exits_2(self):
        self.assertEqual(cli_main([self._write("{not json")]), 2)
        self.assertEqual(
            cli_main([self._write({"tickets": [{"unit": "1A"}]})]), 2)
        self.assertEqual(cli_main(["/nonexistent/tickets.json"]), 2)

    def test_cli_ag2_without_package_exits_2(self):
        try:
            import autogen  # noqa: F401
            self.skipTest("ag2 installed; adapter path not forced")
        except ImportError:
            pass
        path = self._write(one_ticket())
        self.assertEqual(cli_main([path, "--ag2"]), 2)

    def test_validation_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            triage({"tickets": [{"id": "A"}, {"id": "A"}]})
        with self.assertRaises(ValueError):
            triage(one_ticket(submitted_at="not-a-date"))
        with self.assertRaises(ValueError):
            triage(one_ticket(estimated_cost_usd=-5))
        with self.assertRaises(ValueError):
            load_dataset(self._write({"nope": []}))


if __name__ == "__main__":
    unittest.main()
