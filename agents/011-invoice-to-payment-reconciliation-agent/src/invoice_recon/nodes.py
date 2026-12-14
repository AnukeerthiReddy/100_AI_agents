"""Deterministic reconciliation rules as graph nodes.

Pipeline: match -> variance -> decision -> coordinator
(extract_normalize lives in data.py). Rules decide PAY / HOLD / ESCALATE;
the optional LLM only explains afterwards and cannot change a decision.

Rule IDs
--------
REC001 duplicate invoice in batch        REC008 unit-price variance vs PO
REC002 already paid / partial payment    REC009 tax variance
REC003 bank details != vendor master     REC010 invoice arithmetic mismatch
REC004 missing / unknown PO              REC011 no goods receipt for PO
REC005 vendor != PO vendor               REC012 line not on PO (unknown SKU)
REC006 qty billed > qty received         REC013 currency mismatch vs PO
REC007 qty billed > qty ordered          REC014 vendor bank changed recently
"""
from __future__ import annotations

from decimal import Decimal

from .models import (Decision, Finding, InvoiceResult, ReconState, Severity,
                     money)

PRICE_TOLERANCE_PCT = Decimal("0.01")    # 1% unit-price tolerance
TAX_TOLERANCE = Decimal("0.02")          # 2 cents rounding tolerance
BANK_CHANGE_WINDOW_DAYS = 30             # fraud-signal lookback


# ---------------------------------------------------------------- match node
def match_node(state: ReconState) -> ReconState:
    """Identity-level checks: duplicates, prior payments, PO/vendor/bank."""
    seen: dict[str, str] = {}  # fingerprint -> first invoice_id
    paid = {p.fingerprint: p for p in state.payments if p.status == "paid"}

    for result in state.results:
        inv = result.invoice
        vendor = state.vendors.get(inv.vendor_id)
        po = state.purchase_orders.get(inv.po_id) if inv.po_id else None

        # REC001 — duplicate invoice (same vendor + invoice number)
        first = seen.get(inv.fingerprint)
        if first:
            result.add(Finding(
                "REC001", Severity.CRITICAL, "Duplicate invoice",
                f"Same vendor + invoice number as {first} already in this batch; "
                "paying both would be a duplicate payment.",
                expected="one invoice per vendor + invoice number",
                actual=f"{inv.vendor_id} / {inv.invoice_number} (again)"))
        else:
            seen[inv.fingerprint] = inv.invoice_id
            result.check("REC001", "Duplicate invoice", True,
                         "First occurrence of this vendor + invoice number.")

        # REC002 — already paid (full) or partially paid
        prior = paid.get(inv.fingerprint)
        if prior and prior.amount >= inv.total:
            result.add(Finding(
                "REC002", Severity.CRITICAL, "Already paid",
                f"Payment {prior.payment_id} of {prior.amount} already settled "
                "this invoice; a second payment would duplicate it.",
                expected="no prior payment", actual=f"paid {prior.amount}"))
        elif prior:
            result.add(Finding(
                "REC002", Severity.HIGH, "Partially paid",
                f"Payment {prior.payment_id} covered {prior.amount} of "
                f"{inv.total}; reconcile the remaining "
                f"{money(inv.total - prior.amount)} before paying more.",
                expected=str(inv.total), actual=f"paid {prior.amount}"))
        else:
            result.check("REC002", "Already paid", True, "No prior payment found.")

        # REC004 — missing / unknown PO (no 3-way match possible)
        if po is None:
            result.add(Finding(
                "REC004", Severity.HIGH, "Missing purchase order",
                "Invoice references no PO in the system"
                + (f" (po_id={inv.po_id!r} not found)" if inv.po_id else "")
                + "; 3-way match cannot be performed.",
                expected="valid po_id", actual=inv.po_id or "(none)"))
        else:
            result.check("REC004", "Missing purchase order", True,
                         f"Matched to {po.po_id}.")

            # REC005 — invoice vendor is not the PO vendor
            if inv.vendor_id != po.vendor_id:
                result.add(Finding(
                    "REC005", Severity.CRITICAL, "Vendor mismatch",
                    f"Invoice is from {inv.vendor_id} but {po.po_id} was issued "
                    f"to {po.vendor_id}.",
                    expected=po.vendor_id, actual=inv.vendor_id))
            else:
                result.check("REC005", "Vendor mismatch", True,
                             "Invoice vendor matches PO vendor.")

            # REC013 — currency mismatch
            if inv.currency != po.currency:
                result.add(Finding(
                    "REC013", Severity.HIGH, "Currency mismatch",
                    f"Invoice is in {inv.currency}, PO is in {po.currency}; "
                    "amounts are not comparable without an FX rate.",
                    expected=po.currency, actual=inv.currency))
            else:
                result.check("REC013", "Currency mismatch", True,
                             f"Both in {po.currency}.")

            # REC011 — PO exists but nothing was received
            if not state.receipts_by_po.get(po.po_id):
                result.add(Finding(
                    "REC011", Severity.HIGH, "No goods receipt",
                    f"No receipt recorded against {po.po_id}; cannot confirm "
                    "the goods/services were delivered.",
                    expected=">= 1 receipt", actual="0 receipts"))
            else:
                result.check("REC011", "No goods receipt", True,
                             f"{len(state.receipts_by_po[po.po_id])} receipt(s) on file.")

        # REC003 / REC014 — bank-detail fraud signals
        if vendor is None:
            result.add(Finding(
                "REC003", Severity.CRITICAL, "Unknown vendor",
                f"Vendor {inv.vendor_id} is not in the vendor master; "
                "remittance details cannot be verified.",
                expected="known vendor", actual=inv.vendor_id))
        elif inv.bank_last4 and vendor.bank_last4 and inv.bank_last4 != vendor.bank_last4:
            result.add(Finding(
                "REC003", Severity.CRITICAL, "Bank details differ from vendor master",
                "Remittance bank account on the invoice does not match the "
                "account on file — classic invoice-redirection fraud signal. "
                "Verify out-of-band before any payment.",
                expected=f"account ending {vendor.bank_last4}",
                actual=f"account ending {inv.bank_last4}"))
        else:
            result.check("REC003", "Bank details differ from vendor master", True,
                         "Remittance details match vendor master (or none printed).")
            changed = vendor.bank_changed_date
            if changed and 0 <= (inv.invoice_date - changed).days <= BANK_CHANGE_WINDOW_DAYS:
                result.add(Finding(
                    "REC014", Severity.CRITICAL, "Vendor bank details changed recently",
                    f"Vendor master bank account changed on {changed.isoformat()}, "
                    f"{(inv.invoice_date - changed).days} day(s) before this invoice. "
                    "Confirm the change with a known contact, not the invoice.",
                    expected=f"no change within {BANK_CHANGE_WINDOW_DAYS} days",
                    actual=f"changed {changed.isoformat()}"))
            else:
                result.check("REC014", "Vendor bank details changed recently", True,
                             "No recent bank-detail change.")

    state.nodes_run.append("match")
    return state


# ------------------------------------------------------------- variance node
def _received_qty(state: ReconState, po_id: str, sku: str) -> Decimal:
    total = Decimal("0")
    for receipt in state.receipts_by_po.get(po_id, []):
        for line in receipt.lines:
            if line.sku == sku:
                total += line.qty
    return total


def variance_node(state: ReconState) -> ReconState:
    """Amount-level checks: quantities, prices, tax, arithmetic (Decimal)."""
    for result in state.results:
        inv = result.invoice
        po = state.purchase_orders.get(inv.po_id) if inv.po_id else None

        # REC010 — invoice arithmetic: subtotal + tax == total
        computed_total = money(inv.subtotal + inv.tax_amount)
        if computed_total != inv.total:
            result.add(Finding(
                "REC010", Severity.HIGH, "Invoice arithmetic mismatch",
                f"Lines sum to {inv.subtotal} + tax {inv.tax_amount} = "
                f"{computed_total}, but the invoice total says {inv.total}.",
                expected=str(computed_total), actual=str(inv.total)))
        else:
            result.check("REC010", "Invoice arithmetic mismatch", True,
                         f"{inv.subtotal} + {inv.tax_amount} = {inv.total}.")

        if po is None:
            continue  # PO-dependent checks already flagged by REC004

        expected_subtotal = Decimal("0")
        for line in inv.lines:
            po_line = po.line_for(line.sku)
            if po_line is None:
                result.add(Finding(
                    "REC012", Severity.HIGH, "Line not on purchase order",
                    f"SKU {line.sku} was billed but never ordered on {po.po_id}.",
                    expected="SKU on PO", actual=line.sku))
                continue
            result.check("REC012", f"Line {line.sku} on PO", True,
                         f"{line.sku} is on {po.po_id}.")

            received = _received_qty(state, po.po_id, line.sku)
            if line.qty > received:
                result.add(Finding(
                    "REC006", Severity.HIGH, "Billed more than received",
                    f"{line.sku}: billed qty {line.qty} but only {received} "
                    "received per goods receipts.",
                    expected=f"<= {received}", actual=str(line.qty)))
            else:
                result.check("REC006", f"Qty received ({line.sku})", True,
                             f"Billed {line.qty} <= received {received}.")

            if line.qty > po_line.qty:
                result.add(Finding(
                    "REC007", Severity.HIGH, "Billed more than ordered",
                    f"{line.sku}: billed qty {line.qty} exceeds PO qty "
                    f"{po_line.qty}.",
                    expected=f"<= {po_line.qty}", actual=str(line.qty)))
            else:
                result.check("REC007", f"Qty ordered ({line.sku})", True,
                             f"Billed {line.qty} <= ordered {po_line.qty}.")

            # REC008 — unit price vs PO price (1% tolerance)
            if po_line.unit_price > 0:
                variance_pct = abs(line.unit_price - po_line.unit_price) / po_line.unit_price
                if variance_pct > PRICE_TOLERANCE_PCT:
                    result.add(Finding(
                        "REC008", Severity.HIGH, "Unit-price variance",
                        f"{line.sku}: billed {line.unit_price} vs PO price "
                        f"{po_line.unit_price} "
                        f"({(variance_pct * 100).quantize(Decimal('0.1'))}% variance, "
                        f"tolerance {PRICE_TOLERANCE_PCT * 100}%).",
                        expected=str(po_line.unit_price),
                        actual=str(line.unit_price)))
                else:
                    result.check("REC008", f"Unit price ({line.sku})", True,
                                 f"{line.unit_price} within tolerance of "
                                 f"{po_line.unit_price}.")

            # Expected value: PO price, capped at qty actually received.
            billable_qty = min(line.qty, received, po_line.qty)
            expected_subtotal += money(billable_qty * po_line.unit_price)

        # REC009 — tax vs PO tax rate applied to billed subtotal
        expected_tax = money(inv.subtotal * po.tax_rate)
        if abs(inv.tax_amount - expected_tax) > TAX_TOLERANCE:
            result.add(Finding(
                "REC009", Severity.HIGH, "Tax variance",
                f"Tax billed {inv.tax_amount}; expected {expected_tax} "
                f"({(po.tax_rate * 100).normalize()}% of subtotal {inv.subtotal}).",
                expected=str(expected_tax), actual=str(inv.tax_amount)))
        else:
            result.check("REC009", "Tax variance", True,
                         f"Tax {inv.tax_amount} matches {(po.tax_rate * 100).normalize()}% rate.")

        result.expected_total = money(
            expected_subtotal + money(expected_subtotal * po.tax_rate))

    state.nodes_run.append("variance")
    return state


# ------------------------------------------------------------- decision node
def decision_node(state: ReconState) -> ReconState:
    """PAY / HOLD / ESCALATE from findings. Recommendation only — this
    agent has no payment-execution tool; a human approves every payment."""
    for result in state.results:
        actions = [f.action for f in result.findings if f.action]
        if Decision.ESCALATE in actions:
            result.decision = Decision.ESCALATE
        elif Decision.HOLD in actions:
            result.decision = Decision.HOLD
        else:
            result.decision = Decision.PAY
        result.recommended_amount = (
            result.invoice.total if result.decision is Decision.PAY
            else Decimal("0.00"))
        result.check("DECISION", "Decision", result.decision is Decision.PAY,
                     f"{result.decision.value} — "
                     + ("all checks passed; recommend approve for payment."
                        if result.decision is Decision.PAY else
                        f"{len(result.findings)} exception(s): "
                        + ", ".join(f.rule_id for f in result.findings)))
    state.nodes_run.append("decision")
    return state


# ---------------------------------------------------------- coordinator node
def coordinator_node(state: ReconState) -> ReconState:
    """Batch summary: counts, money at risk, exceptions by rule."""
    by_decision = {d.value: [r for r in state.results if r.decision is d]
                   for d in Decision}
    by_rule: dict[str, int] = {}
    for r in state.results:
        for f in r.findings:
            by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1

    def total(results: list[InvoiceResult]) -> str:
        return str(money(sum((r.invoice.total for r in results), Decimal("0"))))

    state.summary = {
        "invoices": len(state.results),
        "pay": len(by_decision["PAY"]),
        "hold": len(by_decision["HOLD"]),
        "escalate": len(by_decision["ESCALATE"]),
        "total_invoiced": total(state.results),
        "recommended_to_pay": total(by_decision["PAY"]),
        "held_amount": total(by_decision["HOLD"]),
        "escalated_amount": total(by_decision["ESCALATE"]),
        "exceptions_by_rule": dict(sorted(by_rule.items())),
        "nodes_run": list(state.nodes_run) + ["coordinator"],
        "llm_status": state.llm_status,
    }
    state.nodes_run.append("coordinator")
    return state
