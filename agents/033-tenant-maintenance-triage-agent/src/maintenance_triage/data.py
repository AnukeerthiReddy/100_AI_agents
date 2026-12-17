"""Load + validate input JSON; intake parsing with PII redaction.

Privacy by construction: tickets are rebuilt from a field whitelist,
so tenant names / emails / phones present in the input are dropped at
intake and can never reach a report, draft, or the LLM narrator.
Email/phone-shaped strings inside the free-text description are
scrubbed too. ``essential_service_dependency`` is taken only as the
tenant stated it — no diagnosis is inferred or stored.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .models import Policy, Ticket, TicketResult, TriageState

# Fields that must never survive intake (values dropped, count kept).
PII_FIELDS = {
    "tenant_name", "tenant_email", "tenant_phone", "name", "email",
    "phone", "contact_name", "contact_email", "contact_phone",
    "resident_name", "resident_email", "resident_phone",
}

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE_RE = re.compile(r"(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]"
                       r"\d{3}[\s.-]\d{4}\b")


def scrub_text(text: str) -> str:
    """Remove email/phone-shaped strings from free text."""
    text = _EMAIL_RE.sub("[redacted-email]", text)
    return _PHONE_RE.sub("[redacted-phone]", text)


def parse_time(value, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be an ISO timestamp string")
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as e:
        raise ValueError(f"{field_name} is not valid ISO time: "
                         f"{value!r}") from e
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def load_dataset(path: str | Path) -> dict:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"malformed JSON in {path}: {e}") from e
    validate_dataset(raw)
    return raw


def validate_dataset(raw) -> None:
    if not isinstance(raw, dict):
        raise ValueError("dataset must be a JSON object")
    if "tickets" not in raw or not isinstance(raw["tickets"], list):
        raise ValueError("dataset.tickets must be a list")
    for key in ("open_tickets", "repair_history"):
        if key in raw and not isinstance(raw[key], list):
            raise ValueError(f"dataset.{key} must be a list")
    if "policy" in raw and not isinstance(raw["policy"], dict):
        raise ValueError("dataset.policy must be an object")
    if "reference_time" in raw:
        parse_time(raw["reference_time"], "reference_time")
    seen: set[str] = set()
    for i, t in enumerate(raw["tickets"]):
        if not isinstance(t, dict):
            raise ValueError(f"tickets[{i}] must be an object")
        tid = t.get("id")
        if not isinstance(tid, str) or not tid.strip():
            raise ValueError(f"tickets[{i}].id is required")
        if tid in seen:
            raise ValueError(f"duplicate ticket id in input: {tid}")
        seen.add(tid)
        if "description" in t and not isinstance(t["description"], str):
            raise ValueError(f"tickets[{i}].description must be a string")
        if t.get("submitted_at") is not None:
            parse_time(t["submitted_at"], f"tickets[{i}].submitted_at")
        cost = t.get("estimated_cost_usd")
        if cost is not None and (not isinstance(cost, (int, float))
                                 or isinstance(cost, bool) or cost < 0):
            raise ValueError(
                f"tickets[{i}].estimated_cost_usd must be >= 0")
        photos = t.get("photos", 0)
        if not isinstance(photos, (int, list)) or (
                isinstance(photos, int) and photos < 0):
            raise ValueError(
                f"tickets[{i}].photos must be a count or a list")


def _policy(raw: dict) -> Policy:
    p = raw.get("policy") or {}
    policy = Policy()
    if "approval_threshold_usd" in p:
        value = p["approval_threshold_usd"]
        if not isinstance(value, (int, float)) or value < 0:
            raise ValueError("policy.approval_threshold_usd must be >= 0")
        policy.approval_threshold_usd = float(value)
    for key in ("warranty_callback_days", "repeat_window_days",
                "repeat_threshold"):
        if key in p:
            if not isinstance(p[key], int) or p[key] <= 0:
                raise ValueError(f"policy.{key} must be a positive int")
            setattr(policy, key, p[key])
    return policy


def _ticket(raw_t: dict, reference: datetime) -> tuple[Ticket, int]:
    redacted = sum(1 for k in raw_t if k in PII_FIELDS)
    access = raw_t.get("access") or {}
    if not isinstance(access, dict):
        raise ValueError(f"ticket {raw_t.get('id')}.access must be "
                         "an object")
    redacted += sum(1 for k in access if k in PII_FIELDS)
    photos = raw_t.get("photos", 0)
    unit = raw_t.get("unit")
    ticket = Ticket(
        ticket_id=raw_t["id"].strip(),
        unit=unit.strip() if isinstance(unit, str) and unit.strip()
        else None,
        description=scrub_text(
            (raw_t.get("description") or "").strip()),
        category_hint=(raw_t.get("category_hint") or None),
        submitted_at=(parse_time(raw_t["submitted_at"], "submitted_at")
                      if raw_t.get("submitted_at") else reference),
        permission_to_enter=access.get("permission_to_enter"),
        availability=scrub_text(str(access.get("availability") or "")),
        pets_secured=access.get("pets_secured"),
        photo_count=len(photos) if isinstance(photos, list) else photos,
        estimated_cost_usd=(float(raw_t["estimated_cost_usd"])
                            if raw_t.get("estimated_cost_usd")
                            is not None else None),
        essential_service_dependency=bool(
            raw_t.get("essential_service_dependency", False)),
    )
    if isinstance(ticket.category_hint, str):
        ticket.category_hint = ticket.category_hint.strip().lower() \
            or None
    return ticket, redacted


def intake(state: TriageState) -> TriageState:
    """Role 1 — Intake: validate, redact, build ticket results."""
    raw = state.raw
    validate_dataset(raw)
    state.reference_time = (
        parse_time(raw["reference_time"], "reference_time")
        if raw.get("reference_time") else datetime.now(timezone.utc))
    state.policy = _policy(raw)
    state.open_tickets = list(raw.get("open_tickets") or [])
    state.repair_history = list(raw.get("repair_history") or [])
    for raw_t in raw["tickets"]:
        ticket, redacted = _ticket(raw_t, state.reference_time)
        state.redacted_field_count += redacted
        result = TicketResult(ticket=ticket)
        result.age_hours = max(
            0.0, (state.reference_time - ticket.submitted_at)
            .total_seconds() / 3600.0)
        state.results.append(result)
    state.roles_run.append("Intake")
    state.transcript.append({
        "role": "Intake",
        "message": f"{len(state.results)} ticket(s) accepted; "
                   f"{state.redacted_field_count} personal-data "
                   "field(s) dropped at intake."})
    return state
