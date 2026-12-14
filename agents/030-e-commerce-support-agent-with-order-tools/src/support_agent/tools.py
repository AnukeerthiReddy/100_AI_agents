"""Order tools behind a small registry with JSON-Schema-style specs.

The same registry is exposed three ways (see README):
  1. directly (dependency-free core / tests / CLI),
  2. as a real MCP server (mcp_server.py, `mcp` package),
  3. as LangChain StructuredTools (langchain_adapter.py, `langchain-core`).

Guardrails enforced *inside* the tools, not in the prompt:
- identity: order details require the email on the order; unknown order and
  wrong email return the identical generic error (no order enumeration);
- money: draft_refund only creates a pending draft — it cannot pay out;
- arguments are validated against the schema; unknown tools/args rejected.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass
from datetime import date
from typing import Callable

from .data import OrderStore
from .policy import Policy, check_return_eligibility

GENERIC_IDENTITY_ERROR = {
    "ok": False,
    "error_code": "IDENTITY_NOT_VERIFIED",
    "message": ("I couldn't verify that order with the email provided. "
                "Please check the order number and the email used at checkout."),
}


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict          # JSON-schema-ish: {field: {type, required, enum?}}
    fn: Callable[..., dict]

    def spec(self) -> dict:
        return {"name": self.name, "description": self.description,
                "parameters": self.parameters}


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> list[dict]:
        return [t.spec() for t in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    def call(self, name: str, arguments: dict | None = None) -> dict:
        arguments = arguments or {}
        tool = self._tools.get(name)
        if tool is None:
            return {"ok": False, "error_code": "UNKNOWN_TOOL",
                    "message": f"No tool named '{name}'."}
        for field_name, schema in tool.parameters.items():
            if schema.get("required") and not arguments.get(field_name):
                return {"ok": False, "error_code": "MISSING_ARGUMENT",
                        "message": f"Tool '{name}' requires '{field_name}'."}
            value = arguments.get(field_name)
            if value is not None and "enum" in schema and value not in schema["enum"]:
                return {"ok": False, "error_code": "INVALID_ARGUMENT",
                        "message": f"'{field_name}' must be one of {schema['enum']}."}
        extra = set(arguments) - set(tool.parameters)
        if extra:
            return {"ok": False, "error_code": "INVALID_ARGUMENT",
                    "message": f"Unexpected argument(s): {sorted(extra)}"}
        return tool.fn(**arguments)


def build_registry(store: OrderStore, today: date,
                   policy: Policy = Policy()) -> ToolRegistry:
    registry = ToolRegistry()
    draft_ids = itertools.count(1)
    ticket_ids = itertools.count(1)

    def verified_order(order_id: str, email: str):
        order = store.get(order_id)
        if order is None or order.customer_email.lower() != email.strip().lower():
            return None
        return order

    def lookup_order(order_id: str, email: str) -> dict:
        order = verified_order(order_id, email)
        if order is None:
            return dict(GENERIC_IDENTITY_ERROR)
        return {"ok": True, "order": order.public_summary()}

    def estimate_delivery(order_id: str, email: str) -> dict:
        order = verified_order(order_id, email)
        if order is None:
            return dict(GENERIC_IDENTITY_ERROR)
        if order.status == "delivered":
            return {"ok": True, "order_id": order.order_id, "status": "delivered",
                    "delivered_on": order.delivered_on.isoformat()}
        if order.status == "cancelled":
            return {"ok": True, "order_id": order.order_id, "status": "cancelled",
                    "message": "This order was cancelled and will not be delivered."}
        eta = order.estimated_delivery
        return {"ok": True, "order_id": order.order_id, "status": order.status,
                "estimated_delivery": eta.isoformat() if eta else None,
                "days_remaining": (eta - today).days if eta else None,
                "carrier": order.carrier, "tracking_id": order.tracking_id}

    def return_eligibility(order_id: str, email: str,
                           reason: str = "changed_mind") -> dict:
        order = verified_order(order_id, email)
        if order is None:
            return dict(GENERIC_IDENTITY_ERROR)
        result = check_return_eligibility(order, today, reason, policy)
        return {"ok": True, "order_id": order.order_id, **result.__dict__}

    def draft_refund(order_id: str, email: str, reason: str = "changed_mind") -> dict:
        """Create a refund *draft*. Never pays out; a human must approve."""
        order = verified_order(order_id, email)
        if order is None:
            return dict(GENERIC_IDENTITY_ERROR)
        result = check_return_eligibility(order, today, reason, policy)
        if not result.eligible:
            return {"ok": False, "error_code": result.reason_code,
                    "message": result.explanation, "draft_created": False}
        draft = {
            "draft_id": f"RFD-{next(draft_ids):04d}",
            "order_id": order.order_id,
            "amount": result.max_refund,
            "reason": reason,
            "status": "pending_human_approval",
            "requires_senior_approval": result.requires_senior_approval,
            "note": "Draft only — no money has moved. A human approves every refund.",
        }
        store.refund_drafts.append(draft)
        return {"ok": True, "draft_created": True, **draft}

    def escalate_to_human(summary: str, order_id: str = "",
                          priority: str = "normal") -> dict:
        ticket = {"ticket_id": f"ESC-{next(ticket_ids):04d}",
                  "order_id": order_id or None, "summary": summary[:500],
                  "priority": priority, "status": "queued_for_human"}
        store.escalations.append(ticket)
        return {"ok": True, **ticket}

    email = {"type": "string", "required": True,
             "description": "Email used at checkout (identity check)"}
    oid = {"type": "string", "required": True, "description": "e.g. ORD-1001"}
    reason = {"type": "string", "required": False,
              "enum": ["changed_mind", "damaged", "defective", "wrong_item", "other"]}
    registry.register(Tool("lookup_order",
                           "Look up order status/items after identity verification.",
                           {"order_id": oid, "email": email}, lookup_order))
    registry.register(Tool("estimate_delivery",
                           "Estimate delivery date for a verified order.",
                           {"order_id": oid, "email": email}, estimate_delivery))
    registry.register(Tool("check_return_eligibility",
                           "Deterministic return-window/final-sale eligibility check.",
                           {"order_id": oid, "email": email, "reason": reason},
                           return_eligibility))
    registry.register(Tool("draft_refund",
                           "Draft a refund for human approval. Never pays out directly.",
                           {"order_id": oid, "email": email, "reason": reason},
                           draft_refund))
    registry.register(Tool("escalate_to_human",
                           "Hand the conversation to a human support agent.",
                           {"summary": {"type": "string", "required": True},
                            "order_id": {"type": "string", "required": False},
                            "priority": {"type": "string", "required": False,
                                         "enum": ["low", "normal", "high"]}},
                           escalate_to_human))
    return registry
