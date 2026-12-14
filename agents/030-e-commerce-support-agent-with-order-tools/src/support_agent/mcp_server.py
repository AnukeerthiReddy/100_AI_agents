"""Real MCP server exposing the order tools (requires `pip install mcp`).

Verified against mcp 2.3.0 (`MCPServer`); on mcp<2 the class is FastMCP —
pin `mcp>=2` as in requirements.txt. The tool implementations are the same
registry functions the CLI/tests use, so guardrails are identical over MCP:
identity checks and draft-only refunds live inside the tools.
Run: PYTHONPATH=src python3 -m support_agent.cli --mcp   (stdio transport)
"""
from __future__ import annotations

import json
from datetime import date

from .data import OrderStore
from .tools import build_registry


def build_mcp_server(store: OrderStore | None = None, today: date | None = None):
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError as e:  # pragma: no cover - exercised only without mcp
        raise RuntimeError(
            "The 'mcp' package (>=2) is required for the MCP server: "
            "pip install -r requirements.txt") from e

    registry = build_registry(store or OrderStore(), today or date.today())
    server = MCPServer("ecommerce-support-tools")

    # Explicit typed wrappers (MCP derives schemas from signatures).
    @server.tool()
    def lookup_order(order_id: str, email: str) -> str:
        """Look up order status/items after identity verification."""
        return json.dumps(registry.call(
            "lookup_order", {"order_id": order_id, "email": email}))

    @server.tool()
    def estimate_delivery(order_id: str, email: str) -> str:
        """Estimate delivery date for a verified order."""
        return json.dumps(registry.call(
            "estimate_delivery", {"order_id": order_id, "email": email}))

    @server.tool()
    def check_return_eligibility(order_id: str, email: str,
                                 reason: str = "changed_mind") -> str:
        """Deterministic return-window/final-sale eligibility check."""
        return json.dumps(registry.call(
            "check_return_eligibility",
            {"order_id": order_id, "email": email, "reason": reason}))

    @server.tool()
    def draft_refund(order_id: str, email: str,
                     reason: str = "changed_mind") -> str:
        """Draft a refund for human approval. Never pays out directly."""
        return json.dumps(registry.call(
            "draft_refund",
            {"order_id": order_id, "email": email, "reason": reason}))

    @server.tool()
    def escalate_to_human(summary: str, order_id: str = "",
                          priority: str = "normal") -> str:
        """Hand the conversation to a human support agent."""
        return json.dumps(registry.call(
            "escalate_to_human",
            {"summary": summary, "order_id": order_id, "priority": priority}))

    return server


def serve_stdio() -> None:  # pragma: no cover - blocking server loop
    build_mcp_server().run()
