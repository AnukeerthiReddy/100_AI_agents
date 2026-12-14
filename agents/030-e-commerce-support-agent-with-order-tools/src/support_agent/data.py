"""Synthetic order store. All customers, emails, and orders are invented
(example.com addresses); no real customer data anywhere in this project.
Dates are fixed so the demo/evals are reproducible with --today 2026-12-13.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Order:
    order_id: str
    customer_email: str
    items: list[dict]
    total: float
    status: str  # processing | shipped | delivered | cancelled
    placed_on: date
    shipped_on: date | None = None
    delivered_on: date | None = None
    estimated_delivery: date | None = None
    carrier: str | None = None
    tracking_id: str | None = None
    final_sale: bool = False

    def public_summary(self) -> dict:
        return {
            "order_id": self.order_id,
            "status": self.status,
            "items": self.items,
            "total": self.total,
            "placed_on": self.placed_on.isoformat(),
            "shipped_on": self.shipped_on.isoformat() if self.shipped_on else None,
            "delivered_on": self.delivered_on.isoformat() if self.delivered_on else None,
            "estimated_delivery": (self.estimated_delivery.isoformat()
                                   if self.estimated_delivery else None),
            "carrier": self.carrier,
            "tracking_id": self.tracking_id,
            "final_sale": self.final_sale,
        }


def _orders() -> dict[str, Order]:
    rows = [
        Order("ORD-1001", "maya@example.com",
              [{"name": "Wireless headphones", "qty": 1, "price": 129.00}],
              129.00, "delivered", date(2026, 12, 1), date(2026, 12, 2),
              date(2026, 12, 5), date(2026, 12, 5), "DemoParcel", "TRK-9001"),
        Order("ORD-1002", "maya@example.com",
              [{"name": "Running shoes", "qty": 1, "price": 89.50}],
              89.50, "shipped", date(2026, 12, 10), date(2026, 12, 11),
              None, date(2026, 12, 16), "DemoParcel", "TRK-9002"),
        Order("ORD-1003", "leo@example.com",
              [{"name": "Ceramic dinner set", "qty": 1, "price": 74.25}],
              74.25, "delivered", date(2026, 10, 15), date(2026, 10, 16),
              date(2026, 10, 20), date(2026, 10, 20), "DemoParcel", "TRK-9003"),
        Order("ORD-1004", "priya@example.com",
              [{"name": "Laptop 14-inch", "qty": 1, "price": 899.00}],
              899.00, "delivered", date(2026, 12, 2), date(2026, 12, 3),
              date(2026, 12, 6), date(2026, 12, 6), "DemoParcel", "TRK-9004"),
        Order("ORD-1005", "leo@example.com",
              [{"name": "Clearance jacket (final sale)", "qty": 1, "price": 49.00}],
              49.00, "delivered", date(2026, 12, 4), date(2026, 12, 5),
              date(2026, 12, 8), date(2026, 12, 8), "DemoParcel", "TRK-9005",
              final_sale=True),
        Order("ORD-1006", "priya@example.com",
              [{"name": "Glass water bottle", "qty": 2, "price": 24.00}],
              48.00, "delivered", date(2026, 10, 28), date(2026, 10, 29),
              date(2026, 11, 1), date(2026, 11, 1), "DemoParcel", "TRK-9006"),
        Order("ORD-1007", "maya@example.com",
              [{"name": "Phone case", "qty": 1, "price": 19.99}],
              19.99, "cancelled", date(2026, 12, 9)),
        Order("ORD-1008", "sam@example.com",
              [{"name": "Mechanical keyboard", "qty": 1, "price": 149.00}],
              149.00, "processing", date(2026, 12, 12),
              estimated_delivery=date(2026, 12, 19)),
    ]
    return {o.order_id: o for o in rows}


class OrderStore:
    """In-memory stand-in for an order-management system / OMS API."""

    def __init__(self, orders: dict[str, Order] | None = None):
        self._orders = orders if orders is not None else _orders()
        self.refund_drafts: list[dict] = []
        self.escalations: list[dict] = []

    def get(self, order_id: str) -> Order | None:
        return self._orders.get(order_id.strip().upper())
