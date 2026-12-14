"""Tests for Agent #2 — stdlib unittest, no dependencies, no model.

Run: PYTHONPATH=src python3 -m unittest discover -s tests
"""
import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pa_doc_checker import check_packets  # noqa: E402
from pa_doc_checker.cli import main as cli_main  # noqa: E402
from pa_doc_checker.data import load_dataset, parse_dataset  # noqa: E402
from pa_doc_checker.models import Decision  # noqa: E402
from pa_doc_checker.report import to_json, to_markdown  # noqa: E402
from pa_doc_checker.roles import ALL_RULES  # noqa: E402

SAMPLES = load_dataset(ROOT / "samples" / "pa_packets.json")
EVALS = json.loads((ROOT / "evals" / "eval_cases.json").read_text())


def one_packet(**overrides):
    """A clean single-packet dataset derived from sample PA-001."""
    raw = {"as_of": SAMPLES["as_of"],
           "payer_checklists": copy.deepcopy(SAMPLES["payer_checklists"]),
           "packets": [copy.deepcopy(SAMPLES["packets"][0])]}
    raw["packets"][0].update(overrides)
    return raw


def result_of(raw):
    return check_packets(raw).results[0]


def rules_of(result):
    return [f.rule_id for f in result.findings]


class TestEvalCases(unittest.TestCase):
    def test_at_least_10_eval_cases(self):
        self.assertGreaterEqual(len(EVALS["cases"]), 10)

    def test_all_eval_cases(self):
        for case in EVALS["cases"]:
            with self.subTest(case=case["name"]):
                state = check_packets(case["dataset"])
                by_id = {r.packet.packet_id: r for r in state.results}
                for packet_id, expected in case["expected"].items():
                    result = by_id[packet_id]
                    self.assertEqual(result.decision.value,
                                     expected["decision"])
                    for rule in expected["rules_contains"]:
                        self.assertIn(rule, rules_of(result))
                    for rule in expected.get("rules_absent", []):
                        self.assertNotIn(rule, rules_of(result))

    def test_eval_cases_cover_all_rules(self):
        covered = set()
        for case in EVALS["cases"]:
            for expected in case["expected"].values():
                covered.update(expected["rules_contains"])
        # PA016 covered via unknown-payer case; every rule must appear.
        self.assertEqual(covered, set(ALL_RULES))


class TestSampleBatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = check_packets(copy.deepcopy(SAMPLES))

    def test_summary_counts(self):
        s = self.state.summary
        self.assertEqual(
            (s["packets"], s["ready"], s["needs_fixes"],
             s["escalate_to_human"]), (11, 3, 5, 3))

    def test_every_rule_fires_exactly_once_in_demo(self):
        self.assertEqual(self.state.summary["findings_by_rule"],
                         {rule: 1 for rule in ALL_RULES})

    def test_all_four_roles_run_in_order(self):
        self.assertEqual(self.state.roles_run, [
            "Intake & Completeness Checker",
            "Code & Documentation Matcher",
            "Payer-Requirements Auditor",
            "Packet Coordinator",
        ])

    def test_audit_trail_complete_for_every_packet(self):
        for r in self.state.results:
            audited = [a["rule_id"] for a in r.audit]
            self.assertEqual(sorted(audited[:-1]), sorted(ALL_RULES))
            self.assertEqual(audited[-1], "DECISION")

    def test_fix_checklist_present_when_findings_exist(self):
        for r in self.state.results:
            if r.findings:
                self.assertTrue(r.fix_checklist, r.packet.packet_id)


class TestDecisionLogic(unittest.TestCase):
    def test_clean_packet_ready(self):
        r = result_of(one_packet())
        self.assertEqual(r.decision, Decision.READY)
        self.assertEqual(r.findings, [])

    def test_warnings_do_not_block_ready(self):
        r = result_of(one_packet(submission_deadline="2026-12-16"))
        self.assertEqual(rules_of(r), ["PA011"])
        self.assertEqual(r.decision, Decision.READY)

    def test_critical_beats_major(self):
        raw = one_packet(procedure_code="70553")  # PA012 critical
        raw["packets"][0]["documents"] = [
            d for d in raw["packets"][0]["documents"]
            if d["doc_type"] != "imaging_report"]  # PA001 major
        r = result_of(raw)
        self.assertEqual(r.decision, Decision.ESCALATE_TO_HUMAN)

    def test_unknown_payer_escalates_never_guesses(self):
        r = result_of(one_packet(payer_id="PAYER-NOPE"))
        self.assertIn("PA016", rules_of(r))
        self.assertEqual(r.decision, Decision.ESCALATE_TO_HUMAN)

    def test_per_packet_checklist_override(self):
        raw = one_packet(payer_id="PAYER-CUSTOM", payer_requirements={
            "payer_id": "PAYER-CUSTOM",
            "required_documents": [
                {"doc_type": "pa_request_form", "requires_signature": True}],
            "required_justification_elements": [],
            "covered_procedure_codes": ["72148"],
        })
        r = result_of(raw)
        self.assertEqual(r.decision, Decision.READY)


class TestBoundaries(unittest.TestCase):
    def test_stale_boundary_exact_max_age_passes(self):
        raw = one_packet()
        for d in raw["packets"][0]["documents"]:
            if d["doc_type"] == "clinical_notes":
                d["document_date"] = "2026-09-15"  # exactly 90d before as_of
        self.assertNotIn("PA002", rules_of(result_of(raw)))

    def test_stale_one_day_past_max_age_fails(self):
        raw = one_packet()
        for d in raw["packets"][0]["documents"]:
            if d["doc_type"] == "clinical_notes":
                d["document_date"] = "2026-09-14"  # 91d
        self.assertIn("PA002", rules_of(result_of(raw)))

    def test_newest_copy_governs_staleness_and_signature(self):
        raw = one_packet()
        docs = raw["packets"][0]["documents"]
        old_unsigned = copy.deepcopy(
            next(d for d in docs if d["doc_type"] == "clinical_notes"))
        old_unsigned.update(doc_id="OLD-1", document_date="2026-01-01",
                            signed=False, content_hash="syn-old-1")
        docs.append(old_unsigned)  # fresh signed copy still present
        r = result_of(raw)
        self.assertNotIn("PA002", rules_of(r))
        self.assertNotIn("PA006", rules_of(r))

    def test_deadline_today_is_urgent_not_passed(self):
        r = result_of(one_packet(submission_deadline="2026-12-14"))
        self.assertIn("PA011", rules_of(r))
        self.assertNotIn("PA010", rules_of(r))

    def test_deadline_four_days_out_is_quiet(self):
        r = result_of(one_packet(submission_deadline="2026-12-18"))
        self.assertNotIn("PA011", rules_of(r))

    def test_expiry_today_passes(self):
        raw = one_packet()
        for d in raw["packets"][0]["documents"]:
            if d["doc_type"] == "eligibility_verification":
                d["expires_on"] = "2026-12-14"
        self.assertNotIn("PA003", rules_of(result_of(raw)))


class TestPrivacyGuardrails(unittest.TestCase):
    def test_identifier_value_never_echoed_in_report(self):
        raw = one_packet(note_excerpt="Synthetic; fake id 000-00-1234 here.")
        state = check_packets(raw)
        self.assertIn("PA014", rules_of(state.results[0]))
        self.assertNotIn("000-00-1234", to_markdown(state))
        self.assertNotIn("000-00-1234", to_json(state))

    def test_no_submission_surface(self):
        # The agent must not grow a payer-submission tool by accident.
        import pa_doc_checker
        import pa_doc_checker.cli
        import pa_doc_checker.crew
        import pa_doc_checker.roles
        for module in (pa_doc_checker, pa_doc_checker.cli,
                       pa_doc_checker.crew, pa_doc_checker.roles):
            for name in dir(module):
                self.assertNotIn("submit_to", name)
                self.assertNotIn("send_to_payer", name)

    def test_ollama_explainer_skips_gracefully_and_cannot_decide(self):
        import urllib.error
        with mock.patch("pa_doc_checker.ollama_client.urllib.request.urlopen",
                        side_effect=urllib.error.URLError("down")):
            state = check_packets(one_packet(procedure_code="70553"),
                                  use_ollama=True)
        self.assertTrue(state.llm_status.startswith("skipped"))
        self.assertEqual(state.llm_explanation, "")
        self.assertEqual(state.results[0].decision,
                         Decision.ESCALATE_TO_HUMAN)

    def test_ollama_prompt_carries_no_identifiers_or_notes(self):
        from pa_doc_checker.ollama_client import _exceptions_text
        raw = one_packet(note_excerpt="secret synthetic note text",
                         procedure_code="70553")
        text = _exceptions_text(check_packets(raw))
        self.assertNotIn("secret synthetic note", text)
        self.assertNotIn("PT-SYN-001", text)
        self.assertNotIn("MBR-SYN", text)


class TestInputValidation(unittest.TestCase):
    def test_missing_packets_key_raises(self):
        with self.assertRaises(ValueError):
            parse_dataset({"as_of": "2026-12-14"})

    def test_duplicate_packet_id_raises(self):
        raw = one_packet()
        raw["packets"].append(copy.deepcopy(raw["packets"][0]))
        with self.assertRaises(ValueError):
            parse_dataset(raw)

    def test_bad_date_raises(self):
        with self.assertRaises(ValueError):
            parse_dataset(one_packet(submission_deadline="next Friday"))


class TestCli(unittest.TestCase):
    def test_cli_exit_1_on_escalate(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "report.md"
            code = cli_main([str(ROOT / "samples" / "pa_packets.json"),
                             "-o", str(out)])
            self.assertEqual(code, 1)
            self.assertIn("ESCALATE_TO_HUMAN", out.read_text())

    def test_cli_json_format_and_clean_exit_0(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            data = Path(td) / "clean.json"
            data.write_text(json.dumps(one_packet()))
            out = Path(td) / "report.json"
            code = cli_main([str(data), "--format", "json", "-o", str(out)])
            self.assertEqual(code, 0)
            report = json.loads(out.read_text())
            self.assertEqual(report["summary"]["ready"], 1)

    def test_cli_strict_fails_on_needs_fixes(self):
        import tempfile
        raw = one_packet(member_id="")
        with tempfile.TemporaryDirectory() as td:
            data = Path(td) / "fixes.json"
            data.write_text(json.dumps(raw))
            out = Path(td) / "r.md"
            self.assertEqual(cli_main([str(data), "-o", str(out)]), 0)
            self.assertEqual(
                cli_main([str(data), "--strict", "-o", str(out)]), 1)


class TestCrewAIAdapter(unittest.TestCase):
    def test_adapter_module_imports_without_crewai(self):
        import pa_doc_checker.crewai_adapter as adapter
        self.assertTrue(hasattr(adapter, "check_with_crewai"))
        self.assertTrue(hasattr(adapter, "build_crew"))

    @unittest.skipIf(importlib.util.find_spec("crewai"),
                     "crewai installed; absence path not applicable")
    def test_missing_crewai_raises_actionable_error(self):
        from pa_doc_checker.crewai_adapter import check_with_crewai
        with self.assertRaises(RuntimeError) as ctx:
            check_with_crewai(one_packet())
        self.assertIn("pip install", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
