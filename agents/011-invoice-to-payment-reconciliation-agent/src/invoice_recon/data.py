"""Dataset loading + the extract/normalize node.

Input is one JSON document with ``vendors``, ``purchase_orders``,
``receipts``, ``invoices`` and ``payments`` (see samples/ap_batch.json).
All data in this repo is synthetic.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .models import (Invoice, InvoiceResult, Line, Payment, PurchaseOrder,
                     Receipt, ReconState, Vendor, dec, money)


def load_dataset(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _lines(raw_lines, priced: bool = True) -> list[Line]:
    return [Line(sku=str(l["sku"]).strip().upper(),
                 qty=dec(l["qty"]),
                 unit_price=money(l["unit_price"]) if priced else money(0))
            for l in raw_lines]


def _date(value) -> date | None:
    return date.fromisoformat(value) if value else None


def extract_normalize(state: ReconState) -> ReconState:
    """Parse raw JSON into typed entities; fail loudly on malformed input."""
    raw = state.raw
    for key in ("vendors", "purchase_orders", "receipts", "invoices", "payments"):
        if key not in raw:
            raise ValueError(f"dataset is missing required key: {key!r}")

    for v in raw["vendors"]:
        vendor = Vendor(vendor_id=str(v["vendor_id"]).strip(),
                        name=str(v.get("name", "")).strip(),
                        bank_last4=str(v.get("bank_last4", "")).strip(),
                        bank_changed_date=_date(v.get("bank_changed_date")))
        if vendor.vendor_id in state.vendors:
            raise ValueError(f"duplicate vendor_id in master data: {vendor.vendor_id}")
        state.vendors[vendor.vendor_id] = vendor

    for p in raw["purchase_orders"]:
        po = PurchaseOrder(po_id=str(p["po_id"]).strip(),
                           vendor_id=str(p["vendor_id"]).strip(),
                           currency=str(p.get("currency", "USD")).strip().upper(),
                           tax_rate=dec(p.get("tax_rate", "0")),
                           lines=_lines(p["lines"]))
        if po.po_id in state.purchase_orders:
            raise ValueError(f"duplicate po_id: {po.po_id}")
        state.purchase_orders[po.po_id] = po

    for r in raw["receipts"]:
        receipt = Receipt(receipt_id=str(r["receipt_id"]).strip(),
                          po_id=str(r["po_id"]).strip(),
                          lines=_lines(r["lines"], priced=False))
        state.receipts_by_po.setdefault(receipt.po_id, []).append(receipt)

    for pay in raw["payments"]:
        state.payments.append(Payment(
            payment_id=str(pay["payment_id"]).strip(),
            vendor_id=str(pay["vendor_id"]).strip(),
            invoice_number=str(pay["invoice_number"]).strip(),
            amount=money(pay["amount"]),
            status=str(pay.get("status", "paid")).strip().lower()))

    seen_ids = set()
    for inv in raw["invoices"]:
        invoice = Invoice(
            invoice_id=str(inv["invoice_id"]).strip(),
            vendor_id=str(inv["vendor_id"]).strip(),
            invoice_number=str(inv["invoice_number"]).strip(),
            invoice_date=_date(inv["invoice_date"]),
            po_id=(str(inv["po_id"]).strip() if inv.get("po_id") else None),
            currency=str(inv.get("currency", "USD")).strip().upper(),
            lines=_lines(inv["lines"]),
            tax_amount=money(inv["tax_amount"]),
            total=money(inv["total"]),
            bank_last4=str(inv.get("bank_last4", "")).strip())
        if invoice.invoice_id in seen_ids:
            raise ValueError(f"duplicate invoice_id in batch: {invoice.invoice_id}")
        seen_ids.add(invoice.invoice_id)
        state.invoices.append(invoice)
        state.results.append(InvoiceResult(invoice=invoice))

    state.nodes_run.append("extract_normalize")
    return state
