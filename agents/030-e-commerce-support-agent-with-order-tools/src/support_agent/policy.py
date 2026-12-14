"""Deterministic support policy engine — no model involved.

The LLM (when enabled) may only *phrase* what this engine decides.
It can never widen a return window, raise a refund cap, or approve money.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .data import Order


@dataclass(frozen=True)
class Policy:
    return_window_days: int = 30          # from delivery, standard returns
    damaged_window_days: int = 60         # damaged/defective exception
    refund_draft_cap: float = 200.00      # above this: senior approval flag
    # Refunds are ALWAYS draft-only in this agent; a human approves payment.


@dataclass
class Eligibility:
    eligible: bool
    reason_code: str
    explanation: str
    return_deadline: str | None = None
    max_refund: float = 0.0
    requires_senior_approval: bool = False


def check_return_eligibility(order: Order, today: date, reason: str = "changed_mind",
                             policy: Policy = Policy()) -> Eligibility:
    if order.status == "cancelled":
        return Eligibility(False, "ORDER_CANCELLED",
                           "This order was cancelled, so there is nothing to return.")
    if order.status != "delivered" or order.delivered_on is None:
        return Eligibility(False, "NOT_DELIVERED",
                           f"Returns open after delivery; this order is '{order.status}'.")
    damaged = reason.strip().lower() in {"damaged", "defective", "broken", "wrong_item"}
    if order.final_sale and not damaged:
        return Eligibility(False, "FINAL_SALE",
                           "Final-sale items can't be returned unless damaged or defective.")
    window = policy.damaged_window_days if damaged else policy.return_window_days
    deadline = order.delivered_on + timedelta(days=window)
    if today > deadline:
        return Eligibility(
            False, "WINDOW_EXPIRED",
            f"The {window}-day return window closed on {deadline.isoformat()} "
            f"(delivered {order.delivered_on.isoformat()}).",
            return_deadline=deadline.isoformat())
    return Eligibility(
        True, "ELIGIBLE",
        f"Within the {window}-day window (deadline {deadline.isoformat()}).",
        return_deadline=deadline.isoformat(),
        max_refund=order.total,
        requires_senior_approval=order.total > policy.refund_draft_cap)


ESCALATION_TRIGGERS = {
    "legal": ["lawyer", "legal action", "sue", "court"],
    "chargeback": ["chargeback", "dispute the charge", "bank dispute"],
    "safety": ["caught fire", "injured", "allergic reaction", "unsafe"],
    "abuse_or_distress": ["furious", "worst company", "scam"],
}


def escalation_reason(message: str) -> str | None:
    text = message.lower()
    for reason, phrases in ESCALATION_TRIGGERS.items():
        if any(p in text for p in phrases):
            return reason
    return None
