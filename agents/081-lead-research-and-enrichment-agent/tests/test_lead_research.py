"""Tests for Agent #81 — stdlib unittest, no dependencies.

Run: PYTHONPATH=src python3 -m unittest discover -s tests
"""
import copy
import inspect
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lead_research import research  # noqa: E402
from lead_research.cli import main as cli_main  # noqa: E402
from lead_research.data import load_dataset  # noqa: E402
from lead_research.models import RULES, Decision  # noqa: E402
from lead_research.ollama_client import _summary_text  # noqa: E402
from lead_research.report import to_json, to_markdown  # noqa: E402

SAMPLE = json.loads((ROOT / "samples" / "leads.json").read_text())
EVALS = json.loads((ROOT / "evals" / "eval_cases.json").read_text())["cases"]


def by_id(state):
    return {r.lead.lead_id: r for r in state.results}


def clean_dataset():
    """One perfect-fit lead (from the eval file) as a mutable copy."""
    case = next(c for c in EVALS if c["name"] == "clean-qualified")
    return copy.deepcopy(case["dataset"])


class SampleBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = research(copy.deepcopy(SAMPLE))
        cls.leads = by_id(cls.state)

    def test_sample_counts(self):
        counts = self.state.summary()["decisions"]
        self.assertEqual(counts["QUALIFIED_FOR_HUMAN_REVIEW"], 3)
        self.assertEqual(counts["NURTURE"], 1)
        self.assertEqual(counts["NEEDS_DATA"], 6)
        self.assertEqual(counts["DISQUALIFIED"], 1)
        self.assertEqual(counts["SUPPRESSED_DO_NOT_CONTACT"], 1)

    def test_sample_covers_every_rule(self):
        fired = {rid for r in self.state.results for rid in r.rule_ids}
        self.assertEqual(fired, set(RULES))

    def test_suppression_beats_highest_score(self):
        suppressed = self.leads["LEAD-003"]
        best_qualified = max(r.score for r in self.state.results
                             if r.decision
                             is Decision.QUALIFIED_FOR_HUMAN_REVIEW)
        self.assertGreater(suppressed.score, best_qualified)
        self.assertIs(suppressed.decision,
                      Decision.SUPPRESSED_DO_NOT_CONTACT)
        self.assertIsNone(suppressed.brief)

    def test_warnings_do_not_block_qualification(self):
        lead = self.leads["LEAD-009"]
        self.assertEqual(lead.rule_ids, ["LR008", "LR009"])
        self.assertIs(lead.decision, Decision.QUALIFIED_FOR_HUMAN_REVIEW)

    def test_audit_trail_covers_all_rules(self):
        for r in self.state.results:
            self.assertEqual([a.rule_id for a in r.audit], sorted(RULES))
            for entry in r.audit:
                if entry.rule_id in r.rule_ids:
                    self.assertEqual(entry.status, "fail")

    def test_score_factors_sum_to_score(self):
        for r in self.state.results:
            self.assertAlmostEqual(
                sum(f.points for f in r.score_factors), r.score, places=2)
            self.assertEqual(sum(f.max_points for f in r.score_factors), 100)

    def test_ranking_is_deterministic_with_tiebreak(self):
        ranked = [r.lead.lead_id for r in self.state.ranked()]
        self.assertEqual(ranked[:3], ["LEAD-001", "LEAD-002", "LEAD-009"])
        # Equal-score NEEDS_DATA leads order by lead_id.
        needs = [r.lead.lead_id for r in self.state.ranked()
                 if r.decision is Decision.NEEDS_DATA]
        self.assertEqual(needs[:3], ["LEAD-004", "LEAD-006", "LEAD-007"])

    def test_deterministic_repeat_runs(self):
        again = research(copy.deepcopy(SAMPLE))
        self.assertEqual(to_json(self.state), to_json(again))

    def test_brief_only_for_qualified_and_grounded(self):
        for r in self.state.results:
            if r.decision is Decision.QUALIFIED_FOR_HUMAN_REVIEW:
                self.assertIsNotNone(r.brief)
                for line in (r.brief["why_it_fits"]
                             + r.brief["suggested_talking_points"]):
                    self.assertIn("[source:", line)
                self.assertIn("human", r.brief["note"].lower())
            else:
                self.assertIsNone(r.brief)

    def test_reports_never_print_contact_details(self):
        for report in (to_markdown(self.state), to_json(self.state)):
            for lead in SAMPLE["leads"]:
                if lead.get("email"):
                    self.assertNotIn(lead["email"], report)
                self.assertNotIn(lead["contact_name"], report)
            self.assertNotIn("35-44", report)  # sensitive value dropped

    def test_provenance_recorded_per_field(self):
        lead = self.leads["LEAD-001"]
        self.assertEqual(lead.provenance["industry"]["source"],
                         "enrichment.company_registry")
        self.assertEqual(lead.provenance["technologies"]["source"],
                         "enrichment.tech_stack")
        conflict = self.leads["LEAD-009"]
        self.assertEqual(conflict.enriched["industry"], "FinTech")


class RoutingTests(unittest.TestCase):
    def test_hard_icp_mismatch_beats_high_score(self):
        data = clean_dataset()
        data["leads"][0]["region"] = "EU-DE"
        data["enrichment"]["company_registry"][0]["region"] = "EU-DE"
        result = research(data).results[0]
        self.assertGreater(result.score, 70)
        self.assertIs(result.decision, Decision.DISQUALIFIED)

    def test_unknown_fields_are_not_assumed_fit(self):
        data = clean_dataset()
        data["leads"][0].update(industry=None, employee_count=None,
                                region=None)
        data["enrichment"]["company_registry"] = []
        result = research(data).results[0]
        self.assertNotIn("LR010", result.rule_ids)  # unknown != mismatch
        self.assertIn("LR016", result.rule_ids)
        industry = next(f for f in result.score_factors
                        if f.factor == "industry")
        self.assertEqual(industry.points, 0)

    def test_director_does_not_match_cto_title(self):
        data = clean_dataset()
        data["leads"][0]["contact_title"] = "Director of Operations"
        result = research(data).results[0]
        self.assertIn("LR015", result.rule_ids)
        title = next(f for f in result.score_factors
                     if f.factor == "title_relevance")
        self.assertEqual(title.points, 10)  # senior, not target

    def test_intent_recency_decay(self):
        data = clean_dataset()
        data["enrichment"]["intent_signals"][0].update(
            strength=1.0, observed_at="2026-09-01")  # 105 days old
        result = research(data).results[0]
        intent = next(f for f in result.score_factors
                      if f.factor == "intent")
        self.assertEqual(intent.points, 2.0)  # 20 * 1.0 * 0.1
        self.assertIn("LR014", result.rule_ids)

    def test_sensitive_icp_targeting_rejected(self):
        data = clean_dataset()
        data["icp"]["age_band"] = "35-44"
        with self.assertRaises(ValueError):
            research(data)


class MalformedInputTests(unittest.TestCase):
    def test_missing_icp(self):
        with self.assertRaises(ValueError):
            research({"as_of": "2026-12-15", "leads": [{}]})

    def test_empty_leads(self):
        data = clean_dataset()
        data["leads"] = []
        with self.assertRaises(ValueError):
            research(data)

    def test_duplicate_lead_id(self):
        data = clean_dataset()
        data["leads"].append(copy.deepcopy(data["leads"][0]))
        with self.assertRaises(ValueError):
            research(data)

    def test_inverted_employee_band(self):
        data = clean_dataset()
        data["icp"]["employee_min"] = 5000
        with self.assertRaises(ValueError):
            research(data)

    def test_bad_date_and_bad_strength(self):
        data = clean_dataset()
        data["as_of"] = "15/12/2026"
        with self.assertRaises(ValueError):
            research(data)
        data = clean_dataset()
        data["enrichment"]["intent_signals"][0]["strength"] = 2
        with self.assertRaises(ValueError):
            research(data)

    def test_negative_employee_count(self):
        data = clean_dataset()
        data["leads"][0]["employee_count"] = -5
        with self.assertRaises(ValueError):
            research(data)

    def test_load_dataset_rejects_non_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("not json")
            with self.assertRaises(ValueError):
                load_dataset(path)


class GuardrailTests(unittest.TestCase):
    def test_no_outreach_sending_surface(self):
        import lead_research
        import lead_research.cli
        import lead_research.data
        import lead_research.graph
        import lead_research.nodes
        import lead_research.report
        banned = ("send_email", "send_message", "send_outreach",
                  "outreach_send", "smtp", "mailgun", "sendgrid")
        for module in (lead_research, lead_research.cli,
                       lead_research.data, lead_research.graph,
                       lead_research.nodes, lead_research.report):
            source = inspect.getsource(module).lower()
            for word in banned:
                self.assertNotIn(word, source,
                                 f"{word} found in {module.__name__}")
            for name, _ in inspect.getmembers(module, inspect.isfunction):
                self.assertFalse(name.startswith("send_"), name)

    def test_ollama_prompt_has_no_contact_details(self):
        state = research(copy.deepcopy(SAMPLE))
        summary = _summary_text(state)
        self.assertNotIn("@", summary)
        self.assertNotIn("Northwind", summary)
        self.assertNotIn("(pseudonym)", summary)
        self.assertIn("LEAD-003", summary)
        self.assertIn("LR006", summary)

    def test_ollama_absent_skips_and_decisions_unchanged(self):
        env = {"OLLAMA_HOST": "http://127.0.0.1:9",
               "OLLAMA_MODEL": "llama3.1:8b"}
        with mock.patch.dict(os.environ, env):
            with_llm = research(copy.deepcopy(SAMPLE), use_ollama=True,
                                ollama_timeout=2.0)
        without = research(copy.deepcopy(SAMPLE))
        self.assertTrue(with_llm.llm_status.startswith("skipped"))
        self.assertEqual(
            [(r.lead.lead_id, r.decision, r.score)
             for r in with_llm.results],
            [(r.lead.lead_id, r.decision, r.score)
             for r in without.results])


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            return cli_main(argv)

    def test_sample_exit_1_due_to_suppression(self):
        self.assertEqual(
            self.run_cli([str(ROOT / "samples" / "leads.json")]), 1)

    def test_clean_batch_exit_0_and_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clean.json"
            path.write_text(json.dumps(clean_dataset()))
            self.assertEqual(self.run_cli([str(path)]), 0)
            self.assertEqual(self.run_cli([str(path), "--strict"]), 0)
            out = Path(tmp) / "report.json"
            self.assertEqual(
                self.run_cli([str(path), "--format", "json",
                              "-o", str(out)]), 0)
            payload = json.loads(out.read_text())
            self.assertEqual(payload["summary"]["leads"], 1)

    def test_strict_fails_on_needs_data(self):
        data = clean_dataset()
        data["leads"][0]["email"] = "bad"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "needs.json"
            path.write_text(json.dumps(data))
            self.assertEqual(self.run_cli([str(path)]), 0)
            self.assertEqual(self.run_cli([str(path), "--strict"]), 1)

    def test_malformed_input_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{}")
            self.assertEqual(self.run_cli([str(path)]), 2)
            self.assertEqual(
                self.run_cli([str(Path(tmp) / "missing.json")]), 2)

    def test_langgraph_flag_without_package_exit_2(self):
        try:
            import langgraph  # noqa: F401
        except ImportError:
            self.assertEqual(
                self.run_cli([str(ROOT / "samples" / "leads.json"),
                              "--langgraph"]), 2)
        else:
            self.skipTest("langgraph installed; adapter path not "
                          "exercised in this environment")


class EvalTests(unittest.TestCase):
    def test_eval_cases(self):
        self.assertGreaterEqual(len(EVALS), 18)
        for case in EVALS:
            with self.subTest(case=case["name"]):
                leads = by_id(research(copy.deepcopy(case["dataset"])))
                for lead_id, expected in case["expected"].items():
                    result = leads[lead_id]
                    self.assertEqual(result.decision.value,
                                     expected["decision"])
                    if "rules_exact" in expected:
                        self.assertEqual(sorted(result.rule_ids),
                                         sorted(expected["rules_exact"]))
                    for rid in expected.get("rules_contains", []):
                        self.assertIn(rid, result.rule_ids)
                    for rid in expected.get("rules_not_contains", []):
                        self.assertNotIn(rid, result.rule_ids)

    def test_evals_cover_every_rule(self):
        covered = set()
        for case in EVALS:
            for expected in case["expected"].values():
                covered.update(expected.get("rules_exact", []))
                covered.update(expected.get("rules_contains", []))
        self.assertEqual(covered, set(RULES))


if __name__ == "__main__":
    unittest.main()
