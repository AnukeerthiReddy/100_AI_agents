"""Typed state for the invoice-to-payment reconciliation agent.

Money is ``decimal.Decimal`` everywhere — never float. Amounts enter the
system through :func:`money`, which parses via ``str`` so a JSON ``0.1``
becomes ``Decimal("0.1")`` exactly, not the binary-float expansion.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

CENT = Decimal("0.01")


def money(value) -> Decimal:
    """Parse a money/quantity value exactly and quantize to cents."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def dec(value) -> Decimal:
    """Parse a Decimal exactly without quantizing (rates, quantities)."""
    return Decimal(str(value))


class Decision(str, Enum):
    PAY = "PAY"            # recommend approve for payment (human still approves)
    HOLD = "HOLD"          # correctable exception — do not pay yet
    ESCALATE = "ESCALATE"  # fraud / duplicate-payment signal — investigate


class Severity(str, Enum):
    CRITICAL = "critical"  # forces ESCALATE
    HIGH = "high"          # forces HOLD
    MEDIUM = "medium"      # forces HOLD
    INFO = "info"          # noted, does not block payment


@dataclass
class Finding:
    rule_id: str
    severity: Severity
    title: str
    detail: str
    expected: str = ""
    actual: str = ""

    @property
    def action(self) -> Decision | None:
        if self.severity is Severity.CRITICAL:
            return Decision.ESCALATE
        if self.severity in (Severity.HIGH, Severity.MEDIUM):
            return Decision.HOLD
        return None

    def to_dict(self) -> dict:
        return {"rule_id": self.rule_id, "severity": self.severity.value,
                "title": self.title, "detail": self.detail,
                "expected": self.expected, "actual": self.actual}


@dataclass
class Line:
    sku: str
    qty: Decimal
    unit_price: Decimal = Decimal("0")  # receipts carry qty only

    @property
    def amount(self) -> Decimal:
        return money(self.qty * self.unit_price)


@dataclass
class Vendor:
    vendor_id: str
    name: str
    bank_last4: str                 # bank account on file (last 4 only, synthetic)
    bank_changed_date: date | None = None


@dataclass
class PurchaseOrder:
    po_id: str
    vendor_id: str
    currency: str
    tax_rate: Decimal
    lines: list[Line]

    def line_for(self, sku: str) -> Line | None:
        return next((l for l in self.lines if l.sku == sku), None)


@dataclass
class Receipt:
    receipt_id: str
    po_id: str
    lines: list[Line]  # qty received per sku


@dataclass
class Invoice:
    invoice_id: str
    vendor_id: str
    invoice_number: str
    invoice_date: date
    po_id: str | None
    currency: str
    lines: list[Line]
    tax_amount: Decimal
    total: Decimal
    bank_last4: str = ""  # remittance bank details printed on the invoice

    @property
    def subtotal(self) -> Decimal:
        return money(sum((l.amount for l in self.lines), Decimal("0")))

    @property
    def fingerprint(self) -> str:
        """Duplicate-detection key: vendor + normalized invoice number."""
        num = "".join(c for c in self.invoice_number.upper() if c.isalnum())
        return f"{self.vendor_id}|{num}"


@dataclass
class Payment:
    payment_id: str
    vendor_id: str
    invoice_number: str
    amount: Decimal
    status: str  # "paid" | "pending" | "void"

    @property
    def fingerprint(self) -> str:
        num = "".join(c for c in self.invoice_number.upper() if c.isalnum())
        return f"{self.vendor_id}|{num}"


@dataclass
class InvoiceResult:
    invoice: Invoice
    findings: list[Finding] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)  # every check, pass or fail
    decision: Decision | None = None
    recommended_amount: Decimal = Decimal("0.00")
    expected_total: Decimal | None = None  # PO-priced, receipt-capped total

    def check(self, rule_id: str, name: str, passed: bool, detail: str) -> None:
        self.audit.append({"rule_id": rule_id, "check": name,
                           "result": "pass" if passed else "fail",
                           "detail": detail})

    def add(self, finding: Finding) -> None:
        self.findings.append(finding)
        self.check(finding.rule_id, finding.title, False, finding.detail)

    def to_dict(self) -> dict:
        inv = self.invoice
        return {
            "invoice_id": inv.invoice_id,
            "vendor_id": inv.vendor_id,
            "invoice_number": inv.invoice_number,
            "po_id": inv.po_id,
            "currency": inv.currency,
            "invoice_total": str(inv.total),
            "expected_total": str(self.expected_total) if self.expected_total is not None else None,
            "decision": self.decision.value if self.decision else None,
            "recommended_amount": str(self.recommended_amount),
            "findings": [f.to_dict() for f in self.findings],
            "audit_trail": self.audit,
        }


@dataclass
class ReconState:
    """Shared graph state; every node is a plain ``state -> state`` function."""
    raw: dict
    vendors: dict[str, Vendor] = field(default_factory=dict)
    purchase_orders: dict[str, PurchaseOrder] = field(default_factory=dict)
    receipts_by_po: dict[str, list[Receipt]] = field(default_factory=dict)
    payments: list[Payment] = field(default_factory=list)
    invoices: list[Invoice] = field(default_factory=list)
    results: list[InvoiceResult] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    llm_explanation: str = ""
    llm_status: str = "not requested (mock mode)"
    nodes_run: list[str] = field(default_factory=list)
