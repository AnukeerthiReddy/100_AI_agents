"""Tests for Agent #11. Stdlib unittest (pytest-compatible), no installs.

Run: PYTHONPATH=src python3 -m unittest discover -s tests
"""
import copy
import json
import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from invoice_recon import reconcile  # noqa: E402
from invoice_recon.cli import main as cli_main  # noqa: E402
from invoice_recon.data import load_dataset  # noqa: E402
from invoice_recon.models import Decision, money  # noqa: E402
from invoice_recon.report import to_json, to_markdown  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "ap_batch.json"
EVALS = ROOT / "evals" / "eval_cases.json"


def base_dataset():
    return {
        "vendors": [{"vendor_id": "V1", "name": "Vendor One", "bank_last4": "1111"}],
        "purchase_orders": [{"po_id": "PO-1", "vendor_id": "V1", "currency": "USD",
                             "tax_rate": "0.10",
                             "lines": [{"sku": "SKU1", "qty": 10, "unit_price": "100.00"}]}],
        "receipts": [{"receipt_id": "GR-1", "po_id": "PO-1",
                      "lines": [{"sku": "SKU1", "qty": 10}]}],
        "payments": [],
        "invoices": [{"invoice_id": "I1", "vendor_id": "V1", "invoice_number": "N1",
                      "invoice_date": "2026-12-01", "po_id": "PO-1", "currency": "USD",
                      "lines": [{"sku": "SKU1", "qty": 10, "unit_price": "100.00"}],
                      "tax_amount": "100.00", "total": "1100.00", "bank_last4": "1111"}],
    }


def run(mutator=None):
    data = base_dataset()
    if mutator:
        mutator(data)
    return reconcile(data)


def rules(result):
    return [f.rule_id for f in result.findings]


class TestDecisions(unittest.TestCase):
    def test_clean_match_pays_full_amount(self):
        r = run().results[0]
        self.assertIs(r.decision, Decision.PAY)
        self.assertEqual(r.recommended_amount, Decimal("1100.00"))
        self.assertEqual(r.findings, [])
        self.assertTrue(all(a["result"] == "pass" for a in r.audit))

    def test_duplicate_invoice_escalates_second_only(self):
        def mut(d):
            i2 = copy.deepcopy(d["invoices"][0])
            i2.update(invoice_id="I2", invoice_number="n 1")  # formatting variant
            d["invoices"].append(i2)
        state = run(mut)
        self.assertIs(state.results[0].decision, Decision.PAY)
        self.assertIs(state.results[1].decision, Decision.ESCALATE)
        self.assertIn("REC001", rules(state.results[1]))
        self.assertEqual(state.results[1].recommended_amount, Decimal("0.00"))

    def test_already_paid_escalates_void_payment_ignored(self):
        state = run(lambda d: d["payments"].append(
            {"payment_id": "P1", "vendor_id": "V1", "invoice_number": "N1",
             "amount": "1100.00", "status": "paid"}))
        self.assertIs(state.results[0].decision, Decision.ESCALATE)
        self.assertIn("REC002", rules(state.results[0]))
        state = run(lambda d: d["payments"].append(
            {"payment_id": "P1", "vendor_id": "V1", "invoice_number": "N1",
             "amount": "1100.00", "status": "void"}))
        self.assertIs(state.results[0].decision, Decision.PAY)

    def test_partial_payment_holds(self):
        state = run(lambda d: d["payments"].append(
            {"payment_id": "P1", "vendor_id": "V1", "invoice_number": "N1",
             "amount": "400.00", "status": "paid"}))
        self.assertIs(state.results[0].decision, Decision.HOLD)
        self.assertIn("REC002", rules(state.results[0]))

    def test_bank_mismatch_escalates(self):
        state = run(lambda d: d["invoices"][0].update(bank_last4="9999"))
        self.assertIs(state.results[0].decision, Decision.ESCALATE)
        self.assertIn("REC003", rules(state.results[0]))

    def test_recent_bank_change_escalates_old_change_does_not(self):
        state = run(lambda d: d["vendors"][0].update(bank_changed_date="2026-11-20"))
        self.assertIn("REC014", rules(state.results[0]))
        state = run(lambda d: d["vendors"][0].update(bank_changed_date="2026-01-01"))
        self.assertIs(state.results[0].decision, Decision.PAY)

    def test_missing_and_unknown_po_hold(self):
        for po_id in (None, "PO-404"):
            state = run(lambda d, p=po_id: d["invoices"][0].update(po_id=p))
            self.assertIs(state.results[0].decision, Decision.HOLD)
            self.assertIn("REC004", rules(state.results[0]))

    def test_vendor_mismatch_escalates(self):
        def mut(d):
            d["vendors"].append({"vendor_id": "V2", "name": "Two", "bank_last4": "2222"})
            d["invoices"][0].update(vendor_id="V2", bank_last4="2222")
        state = run(mut)
        self.assertIs(state.results[0].decision, Decision.ESCALATE)
        self.assertIn("REC005", rules(state.results[0]))

    def test_qty_variances_hold_and_cap_expected_total(self):
        state = run(lambda d: d["receipts"][0]["lines"][0].update(qty=8))
        r = state.results[0]
        self.assertIs(r.decision, Decision.HOLD)
        self.assertIn("REC006", rules(r))
        # Expected = 8 received x PO price 100 + 10% tax
        self.assertEqual(r.expected_total, Decimal("880.00"))

    def test_price_and_tax_variance_hold(self):
        state = run(lambda d: d["invoices"][0].update(
            lines=[{"sku": "SKU1", "qty": 10, "unit_price": "110.00"}],
            tax_amount="110.00", total="1210.00"))
        self.assertIn("REC008", rules(state.results[0]))
        state = run(lambda d: d["invoices"][0].update(
            tax_amount="150.00", total="1150.00"))
        self.assertIn("REC009", rules(state.results[0]))
        self.assertIs(state.results[0].decision, Decision.HOLD)

    def test_arithmetic_unknown_sku_currency_no_receipt(self):
        cases = [
            (lambda d: d["invoices"][0].update(total="1200.00"), "REC010"),
            (lambda d: d["invoices"][0].update(
                lines=[{"sku": "NOPE", "qty": 1, "unit_price": "1000.00"}]), "REC012"),
            (lambda d: d["invoices"][0].update(currency="EUR"), "REC013"),
            (lambda d: d.update(receipts=[]), "REC011"),
        ]
        for mut, rule in cases:
            state = run(mut)
            self.assertIn(rule, rules(state.results[0]), rule)
            self.assertIs(state.results[0].decision, Decision.HOLD, rule)

    def test_escalate_beats_hold(self):
        state = run(lambda d: d["invoices"][0].update(
            bank_last4="9999", tax_amount="150.00", total="1150.00"))
        self.assertIs(state.results[0].decision, Decision.ESCALATE)

    def test_audit_trail_records_pass_and_fail_with_rule_ids(self):
        state = run(lambda d: d["invoices"][0].update(bank_last4="9999"))
        audit = state.results[0].audit
        self.assertTrue(any(a["rule_id"] == "REC003" and a["result"] == "fail"
                            for a in audit))
        self.assertTrue(any(a["rule_id"] == "REC001" and a["result"] == "pass"
                            for a in audit))
        self.assertEqual(audit[-1]["rule_id"], "DECISION")


class TestMoneyAndData(unittest.TestCase):
    def test_money_is_decimal_exact(self):
        self.assertEqual(money(0.1) + money(0.2), Decimal("0.30"))
        self.assertEqual(money("2.675"), Decimal("2.68"))  # ROUND_HALF_UP
        state = run()
        self.assertIsInstance(state.results[0].invoice.total, Decimal)
        self.assertIsInstance(state.results[0].recommended_amount, Decimal)

    def test_malformed_dataset_fails_loudly(self):
        with self.assertRaises(ValueError):
            reconcile({"vendors": []})
        def dup_vendor(d):
            d["vendors"].append(dict(d["vendors"][0]))
        with self.assertRaises(ValueError):
            run(dup_vendor)

    def test_no_payment_execution_surface(self):
        import invoice_recon
        names = [n.lower() for n in dir(invoice_recon)]
        self.assertFalse(any("pay_" in n or n.startswith("execute") for n in names))


class TestSampleBatchAndReports(unittest.TestCase):
    def test_sample_batch_headline_numbers(self):
        state = reconcile(load_dataset(SAMPLE))
        s = state.summary
        self.assertEqual((s["invoices"], s["pay"], s["hold"], s["escalate"]),
                         (15, 2, 8, 5))
        self.assertEqual(s["recommended_to_pay"], "4330.00")
        self.assertEqual(s["total_invoiced"], "21722.77")
        # Every rule REC001-REC014 fires somewhere in the seeded batch.
        self.assertEqual(set(s["exceptions_by_rule"]),
                         {f"REC{n:03d}" for n in range(1, 15)})

    def test_reports_contain_decisions_and_audit(self):
        state = reconcile(load_dataset(SAMPLE))
        md = to_markdown(state)
        self.assertIn("ESCALATE", md)
        self.assertIn("REC003", md)
        self.assertIn("Audit trail", md)
        payload = json.loads(to_json(state))
        self.assertEqual(payload["summary"]["pay"], 2)
        self.assertEqual(len(payload["invoices"]), 15)
        self.assertTrue(all(i["audit_trail"] for i in payload["invoices"]))

    def test_cli_exit_codes(self):
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cli_main([str(SAMPLE)]), 1)  # escalations present
        clean = ROOT / "demo" / "_clean_test.json"
        clean.write_text(json.dumps(base_dataset()))
        try:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(cli_main([str(clean)]), 0)
        finally:
            clean.unlink()


class TestEvalsAndOllama(unittest.TestCase):
    def test_all_eval_cases(self):
        cases = json.loads(EVALS.read_text())["cases"]
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            state = reconcile(case["dataset"])
            by_id = {r.invoice.invoice_id: r for r in state.results}
            for invoice_id, expected in case["expected"].items():
                result = by_id[invoice_id]
                self.assertEqual(result.decision.value, expected["decision"],
                                 case["name"])
                for rule in expected["rules_contains"]:
                    self.assertIn(rule, rules(result), case["name"])

    def test_ollama_unreachable_skips_and_never_changes_decisions(self):
        before = [r.decision for r in reconcile(load_dataset(SAMPLE)).results]
        with mock.patch.dict(os.environ, {"OLLAMA_HOST": "http://127.0.0.1:9"}):
            state = reconcile(load_dataset(SAMPLE), use_ollama=True,
                              ollama_timeout=0.5)
        self.assertIn("skipped", state.llm_status)
        self.assertEqual([r.decision for r in state.results], before)

    def test_langgraph_adapter_if_installed(self):
        try:
            import langgraph  # noqa: F401
        except ImportError:
            self.skipTest("langgraph not installed (optional dependency)")
        from invoice_recon.langgraph_adapter import reconcile_with_langgraph
        state = reconcile_with_langgraph(load_dataset(SAMPLE))
        self.assertEqual((state.summary["pay"], state.summary["hold"],
                          state.summary["escalate"]), (2, 8, 5))


if __name__ == "__main__":
    unittest.main()
