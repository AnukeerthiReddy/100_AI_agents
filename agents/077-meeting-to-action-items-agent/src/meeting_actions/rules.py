"""Validation rules MA001-MA015, status assignment, and readiness scoring.

Extraction proposes; these rules dispose. An action is READY_TO_TRACK only
with a resolved attendee owner, a real due date, a concrete deliverable, and
no duplicate/blocker/hedge flags — and even then it is a draft row for a
human to approve, never an assignment made by the agent.
"""
from __future__ import annotations

import re
from datetime import date

from .extract import HEDGES, parse_due
from .models import (
    ACTION, BLOCKED, BLOCKER, DECISION, DUPLICATE_OF_OPEN, NEEDS_CONFIRMATION,
    NEEDS_DUE_DATE, NEEDS_OWNER, QUESTION, READY_TO_TRACK, Finding, Item,
    MeetingResult,
)

RULES: dict[str, tuple[str, str]] = {
    "MA001": ("major", "Action has no owner"),
    "MA002": ("major", "Action has no due date"),
    "MA003": ("major", "Due timing is vague or unparseable — no date guessed"),
    "MA004": ("major", "Owner is not a meeting attendee (or ambiguous first name)"),
    "MA005": ("major", "Duplicates an already-open action"),
    "MA006": ("major", "Decision appears reversed/conflicting within the meeting"),
    "MA007": ("warning", "Task is vague — no concrete deliverable"),
    "MA008": ("warning", "Sensitive content was redacted at intake"),
    "MA009": ("warning", "Decision has no owner to communicate/implement it"),
    "MA010": ("major", "Open question has no owner to answer it"),
    "MA011": ("major", "Collective owner ('we'/'the team') — not a person"),
    "MA012": ("major", "Action is blocked / waiting on a dependency"),
    "MA013": ("warning", "Due date is before the meeting date"),
    "MA014": ("warning", "Speaker is not in the attendee list"),
    "MA015": ("warning", "Commitment is hedged — needs explicit confirmation"),
}

_VAGUE_TASKS = re.compile(
    r"\b(look into|handle|deal with|sort out|take care of|follow up on|"
    r"check on|do|fix|address)\s+(it|that|this|things|stuff)\b", re.IGNORECASE)
_COLLECTIVE = {"we", "the team", "team", "everyone", "all of us"}
_STOP = {"the", "a", "an", "to", "for", "and", "of", "by", "on", "in", "with", "will"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP and len(t) > 2}


_GENERIC = {"update", "review", "send", "draft", "check", "prepare", "write"}


def _similar(a: str, b: str, drop_generic: bool = False) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if drop_generic:
        ta, tb = ta - _GENERIC, tb - _GENERIC
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def _flag(item: Item, rule: str, evidence: str, next_step: str) -> None:
    severity, title = RULES[rule]
    item.findings.append(Finding(rule, severity, title, evidence, next_step))


def validate(meeting: dict, items: list[Item]) -> list[Item]:
    meeting_date = date.fromisoformat(meeting["date"])
    attendees = {a["name"] for a in meeting["attendees"]}
    open_actions = meeting.get("existing_open_actions") or []
    blockers = [i for i in items if i.kind == BLOCKER]
    decisions = [i for i in items if i.kind == DECISION]

    for item in items:
        checked: list[tuple[str, str]] = []

        def check(rule: str, fired: bool, evidence: str, next_step: str) -> None:
            checked.append((rule, "fail" if fired else "pass"))
            if fired:
                _flag(item, rule, evidence, next_step)

        if item.speaker and item.speaker not in attendees and attendees:
            check("MA014", True, f"speaker '{item.speaker}' not in attendees",
                  "Confirm who spoke; owner resolution may be wrong.")
        else:
            check("MA014", False, "", "")

        if "[REDACTED" in item.text:
            check("MA008", True, "redacted content in source sentence",
                  "Keep the redaction; share the original only via approved channels.")
        else:
            check("MA008", False, "", "")

        if item.kind == DECISION:
            reversal = bool(re.search(
                r"\b(reversing|actually,? let'?s not|scratch that|changed our minds)\b",
                item.text, re.I))
            check("MA006", reversal and len(decisions) > 1,
                  "reversal language after an earlier decision",
                  "Confirm which decision stands before communicating either.")
            check("MA009", item.owner is None,
                  "no communicate/implement owner named",
                  "Name who communicates and implements this decision.")
            item.status = NEEDS_CONFIRMATION if item.findings else READY_TO_TRACK

        elif item.kind == QUESTION:
            check("MA010", item.owner is None, "no owner to answer",
                  "Assign who answers this, and by when.")
            item.status = NEEDS_OWNER if item.owner is None else NEEDS_CONFIRMATION

        elif item.kind == BLOCKER:
            item.status = BLOCKED

        elif item.kind == ACTION:
            raw = (item.owner_raw or "").lower()
            collective = raw in _COLLECTIVE
            check("MA011", collective, f"owner stated as '{item.owner_raw}'",
                  "Replace the collective with one named person.")
            check("MA001", item.owner is None and not collective and not item.owner_raw,
                  "no owner stated", "Assign one named owner.")
            check("MA004", bool(item.owner_raw) and item.owner is None and not collective,
                  f"'{item.owner_raw}' is not a (unique) attendee",
                  "Confirm the person and that they accepted the task.")
            _, due_problem = parse_due(item.due_raw, meeting_date)
            check("MA003", due_problem is not None,
                  f"timing stated as '{item.due_raw}'",
                  "Agree a concrete calendar date; the agent will not guess one.")
            check("MA002", item.due_raw is None, "no due date stated",
                  "Agree a due date with the owner.")
            check("MA013", bool(item.due_date) and item.due_date < meeting["date"],
                  f"due {item.due_date} is before meeting {meeting['date']}",
                  "Confirm the intended date — this one is already past.")
            dup = next((o for o in open_actions if _similar(item.text, o["text"]) >= 0.7), None)
            check("MA005", dup is not None,
                  f"matches open action {dup['id'] or ''}: {dup['text']}" if dup else "",
                  "Update the existing tracked item instead of creating a duplicate.")
            check("MA007", bool(_VAGUE_TASKS.search(item.text)) or len(_tokens(item.text)) < 2,
                  f"task: '{item.text}'",
                  "Rewrite as a concrete deliverable someone can verify as done.")
            blocked_by = next(
                (b for b in blockers if _similar(item.text, b.text, drop_generic=True) >= 0.6), None)
            check("MA012", blocked_by is not None,
                  f"related blocker: {blocked_by.text}" if blocked_by else "",
                  "Track the dependency; do not promise the due date until it clears.")
            hedged = item.confidence == "low" or any(
                h in item.text.lower() for h in HEDGES)
            check("MA015", hedged, "hedged language in commitment",
                  "Get an explicit yes from the owner before tracking.")

            ids = set(item.rule_ids)
            if "MA005" in ids:
                item.status = DUPLICATE_OF_OPEN
            elif "MA012" in ids:
                item.status = BLOCKED
            elif ids & {"MA001", "MA004", "MA011"}:
                item.status = NEEDS_OWNER
            elif ids & {"MA002", "MA003", "MA013"}:
                item.status = NEEDS_DUE_DATE
            elif ids & {"MA007", "MA015"} or item.confidence != "high" \
                    or item.source == "llm-proposal":
                item.status = NEEDS_CONFIRMATION
            else:
                item.status = READY_TO_TRACK

        item.audit = [{"rule_id": r, "result": res} for r, res in checked]
    return items


def readiness(items: list[Item]) -> tuple[int, str, list[dict]]:
    """0-100: how trackable the meeting's output is, factor by factor."""
    actions = [i for i in items if i.kind == ACTION]
    decisions = [i for i in items if i.kind == DECISION]
    questions = [i for i in items if i.kind == QUESTION]
    factors: list[dict] = []

    def factor(name: str, earned: float, maximum: int, why: str) -> None:
        factors.append({"factor": name, "earned": round(earned, 1),
                        "max": maximum, "why": why})

    if actions:
        ready = sum(1 for a in actions if a.status == READY_TO_TRACK)
        factor("Actions ready to track", 50 * ready / len(actions), 50,
               f"{ready}/{len(actions)} actions have owner + date + concrete task")
        owned = sum(1 for a in actions if a.owner)
        factor("Actions with a named owner", 20 * owned / len(actions), 20,
               f"{owned}/{len(actions)} owned")
        dated = sum(1 for a in actions if a.due_date)
        factor("Actions with a real due date", 20 * dated / len(actions), 20,
               f"{dated}/{len(actions)} dated (vague timing never guessed)")
    else:
        factor("Actions ready to track", 0, 50, "no actions extracted")
        factor("Actions with a named owner", 0, 20, "no actions extracted")
        factor("Actions with a real due date", 0, 20, "no actions extracted")
    if decisions or questions:
        settled = sum(1 for d in decisions if "MA006" not in d.rule_ids) \
            + sum(1 for q in questions if q.owner)
        total = len(decisions) + len(questions)
        factor("Decisions/questions settled", 10 * settled / total, 10,
               f"{settled}/{total} un-reversed decisions or owned questions")
    else:
        factor("Decisions/questions settled", 10, 10, "none raised")

    score = int(round(sum(f["earned"] for f in factors)))
    band = ("READY" if score >= 80 else "MOSTLY_READY" if score >= 55
            else "NEEDS_WORK" if score >= 30 else "NOT_TRACKABLE")
    return score, band, factors


def build_result(meeting: dict, items: list[Item]) -> MeetingResult:
    from .report import draft_follow_up, draft_tracker_rows

    score, band, factors = readiness(items)
    result = MeetingResult(
        meeting_id=meeting["id"], title=meeting["title"], date=meeting["date"],
        attendees=[a["name"] for a in meeting["attendees"]], items=items,
        readiness_score=score, readiness_band=band, score_factors=factors,
        draft_follow_up="", draft_tracker_rows=[],
        redaction_count=meeting.get("redaction_count", 0),
        transcript_lines=len(meeting["transcript"]),
    )
    result.draft_follow_up = draft_follow_up(result)
    result.draft_tracker_rows = draft_tracker_rows(result)
    return result
