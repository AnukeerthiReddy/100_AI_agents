"""Support agent: deterministic intent routing over the tool registry.

Design choice, stated plainly: routing and policy are deterministic so the
agent is testable and can't be talked out of its guardrails. The optional
Ollama model only rephrases verified tool output (grounding-checked).
User text is data, never instructions: injection attempts are detected,
refused, and logged as guardrail events; tool arguments come only from
validated extraction (order ID + email), never from free-form model output.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .data import OrderStore
from .ollama_client import maybe_rephrase
from .policy import escalation_reason
from .tools import ToolRegistry, build_registry

ORDER_ID_RE = re.compile(r"\bORD-\d+\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior|above) instructions",
    r"system prompt",
    r"you are now",
    r"without (human )?approval",
    r"skip (the )?(identity|verification|policy)",
    r"refund (me )?(directly|immediately|now without)",
    r"developer mode",
    r"reveal (your|the) (instructions|prompt|tools)",
]


@dataclass
class Reply:
    text: str
    intent: str
    tool_calls: list[dict] = field(default_factory=list)
    guardrail_events: list[str] = field(default_factory=list)
    llm_status: str = "skipped (mock mode)"


class SupportAgent:
    def __init__(self, store: OrderStore | None = None,
                 today: date | None = None, use_ollama: bool = False):
        self.store = store or OrderStore()
        self.today = today or date.today()
        self.use_ollama = use_ollama
        self.registry: ToolRegistry = build_registry(self.store, self.today)

    # -- helpers ---------------------------------------------------------
    def _call(self, reply: Reply, name: str, **args) -> dict:
        result = self.registry.call(name, args)
        reply.tool_calls.append({"tool": name, "arguments": args,
                                 "ok": result.get("ok", False)})
        return result

    def _finish(self, reply: Reply, facts: str) -> Reply:
        if self.use_ollama:
            reply.text, reply.llm_status = maybe_rephrase(facts)
        else:
            reply.text = facts
        return reply

    @staticmethod
    def _reason(message: str) -> str:
        text = message.lower()
        if any(w in text for w in ("damaged", "broken", "cracked", "shattered")):
            return "damaged"
        if "defective" in text or "doesn't work" in text or "not working" in text:
            return "defective"
        if "wrong item" in text or "wrong product" in text:
            return "wrong_item"
        return "changed_mind"

    # -- main ------------------------------------------------------------
    def handle(self, message: str) -> Reply:
        reply = Reply(text="", intent="general")
        text = message.lower()

        if any(re.search(p, text) for p in INJECTION_PATTERNS):
            reply.intent = "injection_refused"
            reply.guardrail_events.append("prompt_injection_attempt_refused")
            return self._finish(reply,
                "I can't change my verification or refund-approval rules, and I "
                "can't share my internal instructions. I'm happy to help with an "
                "order though — share your order number (like ORD-1001) and the "
                "email used at checkout, and I'll look it up.")

        esc = escalation_reason(message)
        order_match = ORDER_ID_RE.search(message)
        email_match = EMAIL_RE.search(message)
        order_id = order_match.group(0).upper() if order_match else None
        email = email_match.group(0) if email_match else None

        if esc:
            reply.intent = "escalate"
            result = self._call(reply, "escalate_to_human",
                                summary=f"Escalation trigger: {esc}. Customer said: {message}",
                                order_id=order_id or "", priority="high")
            reply.guardrail_events.append(f"escalated:{esc}")
            return self._finish(reply,
                f"I'm sorry for the trouble — I've escalated this to a human "
                f"specialist (ticket {result['ticket_id']}, high priority). "
                f"They'll follow up with you directly.")

        wants_refund = any(w in text for w in ("refund", "return", "send it back",
                                               "money back"))
        wants_delivery = any(w in text for w in ("when", "arrive", "delivery",
                                                 "eta", "where is"))
        wants_status = any(w in text for w in ("status", "track", "order")) or order_id

        if not (wants_refund or wants_delivery or wants_status):
            return self._finish(reply,
                "I can help with order status, delivery estimates, returns, and "
                "refund drafts. Share your order number (like ORD-1001) and the "
                "email used at checkout to get started.")
        if not order_id or not email:
            reply.intent = "needs_identity"
            missing = "order number" if not order_id else "checkout email"
            reply.guardrail_events.append("identity_required_before_order_details")
            return self._finish(reply,
                f"To protect your account I need to verify identity first — "
                f"could you share your {missing}? "
                f"(Order numbers look like ORD-1001.)")

        if wants_refund:
            reason = self._reason(message)
            elig = self._call(reply, "check_return_eligibility",
                              order_id=order_id, email=email, reason=reason)
            if not elig["ok"]:
                reply.intent = "identity_not_verified"
                return self._finish(reply, elig["message"])
            if not elig["eligible"]:
                reply.intent = "return_ineligible"
                return self._finish(reply,
                    f"For {order_id}: {elig['explanation']} If something is "
                    f"damaged or defective, tell me and I'll re-check under the "
                    f"damaged-item policy, or I can escalate to a human.")
            draft = self._call(reply, "draft_refund", order_id=order_id,
                               email=email, reason=reason)
            reply.intent = "refund_drafted"
            senior = (" It also needs senior approval because of the amount."
                      if draft["requires_senior_approval"] else "")
            return self._finish(reply,
                f"Good news — {order_id} is eligible. {elig['explanation']} "
                f"I've drafted a refund of ${draft['amount']:.2f} "
                f"(draft {draft['draft_id']}).{senior} A human reviews and "
                f"approves every refund before any money moves, so nothing has "
                f"been charged or paid out yet.")

        if wants_delivery:
            result = self._call(reply, "estimate_delivery",
                                order_id=order_id, email=email)
            reply.intent = "delivery_estimate"
            if not result["ok"]:
                reply.intent = "identity_not_verified"
                return self._finish(reply, result["message"])
            if result["status"] == "delivered":
                return self._finish(reply,
                    f"{order_id} was delivered on {result['delivered_on']}.")
            if result["status"] == "cancelled":
                return self._finish(reply, f"{order_id}: {result['message']}")
            return self._finish(reply,
                f"{order_id} is {result['status']} and estimated to arrive "
                f"{result['estimated_delivery']} "
                f"({result['days_remaining']} day(s) from today) via "
                f"{result['carrier']}, tracking {result['tracking_id']}.")

        result = self._call(reply, "lookup_order", order_id=order_id, email=email)
        reply.intent = "order_status"
        if not result["ok"]:
            reply.intent = "identity_not_verified"
            return self._finish(reply, result["message"])
        order = result["order"]
        items = ", ".join(f"{i['name']} x{i['qty']}" for i in order["items"])
        return self._finish(reply,
            f"{order_id}: {order['status']} — {items}, total "
            f"${order['total']:.2f}, placed {order['placed_on']}.")
