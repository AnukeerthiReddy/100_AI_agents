"""Input loading, validation, and privacy-preserving redaction.

Meetings are rebuilt from a field whitelist at intake: attendee emails,
phones, and any other extra fields are dropped (counted, never echoed), and
email/phone/secret-shaped strings inside transcript text are scrubbed before
extraction, reporting, or any optional LLM call.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE = re.compile(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
_SSN_LIKE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_SECRET = re.compile(
    r"\b(password|passwd|api[_ -]?key|secret|token)\s*(?:is|:|=)\s*\S+", re.IGNORECASE
)

_MEETING_FIELDS = {"id", "title", "date", "attendees", "transcript", "existing_open_actions"}
_ATTENDEE_FIELDS = {"name", "role"}
_LINE_FIELDS = {"speaker", "text", "timestamp"}
_OPEN_FIELDS = {"id", "text", "owner", "due_date"}


def scrub(text: str) -> tuple[str, int]:
    """Replace PII/secret-shaped substrings; return (clean, count)."""
    count = 0
    for pattern, label in (
        (_SECRET, "[REDACTED-SECRET]"),
        (_SSN_LIKE, "[REDACTED-ID]"),
        (_EMAIL, "[REDACTED-EMAIL]"),
        (_PHONE, "[REDACTED-PHONE]"),
    ):
        text, n = pattern.subn(label, text)
        count += n
    return text, count


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def normalise_meeting(raw: Any, index: int) -> dict[str, Any]:
    _require(isinstance(raw, dict), f"meetings[{index}] must be an object")
    dropped = len(set(raw) - _MEETING_FIELDS)
    meeting_id = str(raw.get("id") or f"M-{index + 1}")
    title, n = scrub(str(raw.get("title") or "Untitled meeting"))
    dropped += n
    date = str(raw.get("date") or "")
    _require(
        bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)),
        f"{meeting_id}: 'date' must be ISO YYYY-MM-DD (relative due dates resolve against it)",
    )

    attendees: list[dict[str, str]] = []
    for a in raw.get("attendees") or []:
        _require(isinstance(a, dict) and a.get("name"), f"{meeting_id}: attendee needs a name")
        dropped += len(set(a) - _ATTENDEE_FIELDS)
        name, n = scrub(str(a["name"]).strip())
        dropped += n
        attendees.append({"name": name, "role": str(a.get("role") or "")})

    transcript: list[dict[str, str]] = []
    for line in raw.get("transcript") or []:
        _require(
            isinstance(line, dict) and line.get("speaker") and line.get("text"),
            f"{meeting_id}: transcript line needs speaker and text",
        )
        dropped += len(set(line) - _LINE_FIELDS)
        text, n = scrub(str(line["text"]).strip())
        dropped += n
        transcript.append(
            {"speaker": str(line["speaker"]).strip(), "text": text,
             "timestamp": str(line.get("timestamp") or "")}
        )
    _require(bool(transcript), f"{meeting_id}: transcript is empty")

    open_actions: list[dict[str, str]] = []
    for o in raw.get("existing_open_actions") or []:
        _require(isinstance(o, dict) and o.get("text"), f"{meeting_id}: open action needs text")
        dropped += len(set(o) - _OPEN_FIELDS)
        text, n = scrub(str(o["text"]).strip())
        dropped += n
        open_actions.append(
            {"id": str(o.get("id") or ""), "text": text,
             "owner": str(o.get("owner") or ""), "due_date": str(o.get("due_date") or "")}
        )

    return {
        "id": meeting_id,
        "title": title,
        "date": date,
        "attendees": attendees,
        "transcript": transcript,
        "existing_open_actions": open_actions,
        "redaction_count": dropped,
    }


def load_meetings(path: str | Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "meetings" in data:
        raw_list = data["meetings"]
    elif isinstance(data, dict):
        raw_list = [data]
    elif isinstance(data, list):
        raw_list = data
    else:
        raise ValueError("input must be a meeting object, a list, or {\"meetings\": [...]}")
    _require(isinstance(raw_list, list) and bool(raw_list), "no meetings in input")
    return [normalise_meeting(m, i) for i, m in enumerate(raw_list)]
