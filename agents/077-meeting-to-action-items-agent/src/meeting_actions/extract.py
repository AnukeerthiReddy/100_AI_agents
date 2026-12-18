"""Deterministic extraction of decisions, actions, questions, and blockers.

Pattern-based and auditable: every item keeps the exact transcript sentence
it came from. Relative due dates ("by Friday", "in 3 days", "tomorrow")
resolve against the meeting date; vague timing ("soon", "ASAP", "next week")
is flagged, never guessed into a date.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from .models import ACTION, BLOCKER, DECISION, QUESTION, Item

WEEKDAYS = {d: i for i, d in enumerate(
    ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"])}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])}
MONTHS.update({m[:3]: n for m, n in list(MONTHS.items())})

VAGUE_TIMING = ["soon", "asap", "as soon as possible", "sometime", "next week",
                "in a bit", "when you can", "eventually", "one of these days"]
HEDGES = ["maybe", "probably", "if time", "if i get a chance", "might",
          "try to", "hopefully", "i guess", "we'll see"]

_NAME = r"(?-i:[A-Z][a-z]+(?: [A-Z][a-z]+)?)"
_DUE = (
    r"(?:by|before|due|no later than)\s+"
    r"(?P<due>eod\s+\w+|end of (?:day|week)|tomorrow|today|"
    r"(?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"\d{4}-\d{2}-\d{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?|"
    r"in\s+\d+\s+days?|soon|asap|next week|sometime)"
)


def parse_due(raw: str | None, meeting_date: date) -> tuple[str | None, str | None]:
    """Return (iso_date_or_None, problem_or_None). Never invents a date."""
    if not raw:
        return None, None
    text = raw.strip().lower().rstrip(".")
    if any(v in text for v in VAGUE_TIMING):
        return None, "vague"
    if text in ("today", "end of day", "eod"):
        return meeting_date.isoformat(), None
    if text == "tomorrow":
        return (meeting_date + timedelta(days=1)).isoformat(), None
    m = re.fullmatch(r"in\s+(\d+)\s+days?", text)
    if m:
        return (meeting_date + timedelta(days=int(m.group(1)))).isoformat(), None
    if text == "end of week":
        delta = (4 - meeting_date.weekday()) % 7  # upcoming Friday
        return (meeting_date + timedelta(days=delta)).isoformat(), None
    m = re.fullmatch(r"(?:eod\s+)?(next\s+)?(\w+)", text)
    if m and m.group(2) in WEEKDAYS:
        target = WEEKDAYS[m.group(2)]
        delta = (target - meeting_date.weekday()) % 7
        if m.group(1):  # "next Friday" = the Friday of next week
            delta += 7 if delta else 7
        return (meeting_date + timedelta(days=delta)).isoformat(), None
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat(), None
        except ValueError:
            return None, "unparseable"
    m = re.fullmatch(r"([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?", text)
    if m and m.group(1) in MONTHS:
        try:
            d = date(meeting_date.year, MONTHS[m.group(1)], int(m.group(2)))
        except ValueError:
            return None, "unparseable"
        if d < meeting_date - timedelta(days=180):  # "Jan 5" said in December
            d = date(meeting_date.year + 1, d.month, d.day)
        return d.isoformat(), None
    return None, "unparseable"


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _clean_task(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" .,-")
    text = re.sub(r"^(to|please)\s+", "", text, flags=re.IGNORECASE)
    return text[:1].upper() + text[1:] if text else text


def _split_due(task: str) -> tuple[str, str | None]:
    m = re.search(_DUE, task, flags=re.IGNORECASE)
    if not m:
        m = re.search(r"\b(?P<due>in\s+\d+\s+days?)\b", task, flags=re.IGNORECASE)
    if not m:
        # trailing vague timing without a preposition: "... soon"
        m2 = re.search(r"\b(soon|asap|sometime|next week)\b\.?$", task, flags=re.IGNORECASE)
        if m2:
            return task[: m2.start()].strip(" ,"), m2.group(1)
        return task, None
    return (task[: m.start()] + task[m.end():]).strip(" ,"), m.group("due")


class Extractor:
    def __init__(self, meeting: dict):
        self.meeting = meeting
        self.meeting_date = date.fromisoformat(meeting["date"])
        self.attendees = [a["name"] for a in meeting["attendees"]]
        self._first: dict[str, list[str]] = {}
        for name in self.attendees:
            self._first.setdefault(name.split()[0].lower(), []).append(name)
        self.items: list[Item] = []
        self._n = 0

    def resolve_owner(self, raw: str | None, speaker: str) -> tuple[str | None, str | None]:
        """(resolved_attendee_or_None, raw). Ambiguous first names stay raw."""
        if not raw:
            return None, None
        raw = raw.strip()
        if raw.lower() in ("i", "me", "myself"):
            return self.resolve_owner(speaker, speaker)[0], speaker
        for name in self.attendees:
            if name.lower() == raw.lower():
                return name, raw
        matches = self._first.get(raw.split()[0].lower(), [])
        if len(matches) == 1 and len(raw.split()) == 1:
            return matches[0], raw
        return None, raw

    def _add(self, kind: str, text: str, speaker: str, owner_raw=None,
             due_raw=None, confidence="high") -> Item:
        self._n += 1
        owner, raw = self.resolve_owner(owner_raw, speaker)
        due_iso, _ = parse_due(due_raw, self.meeting_date)
        item = Item(
            item_id=f"{self.meeting['id']}-{self._n:02d}", kind=kind,
            text=_clean_task(text), speaker=speaker, owner=owner, owner_raw=raw,
            due_date=due_iso, due_raw=due_raw, confidence=confidence,
        )
        self.items.append(item)
        return item

    # -- per-sentence patterns, most specific first -------------------------
    def _sentence(self, sentence: str, speaker: str) -> None:
        s = sentence.strip()
        low = s.lower()
        hedged = any(h in low for h in HEDGES)

        # Blockers / risks
        m = re.search(r"\b(blocked by|waiting on|blocker[:\s]|risk[:\s])\s*(.+)", s, re.I)
        if m and not re.search(r"\b(decided|action)\b", low):
            self._add(BLOCKER, s.rstrip("."), speaker)
            return

        # Explicit decision markers (incl. reversals, checked by rules)
        if re.search(r"\b(decision|decided|we agreed|agreed to|final call|"
                     r"we(?:'re| are) going with|approved|reversing|"
                     r"actually,? let'?s not|scratch that)\b", low):
            owner = None
            m = re.search(rf"\b({_NAME})\s+(?:will|to)\s+(?:communicate|announce|own)\b", s)
            if m:
                owner = m.group(1)
            self._add(DECISION, s.rstrip("."), speaker, owner_raw=owner)
            return

        # Open questions
        if re.search(r"\b(open question|still need to decide|tbd|unresolved|"
                     r"not sure (?:yet|whether|who|when))\b", low) or (
            s.endswith("?") and re.search(r"\b(who|when|whether|should we)\b", low)
            and not re.search(r"\bcan you\b", low)
        ):
            owner = None
            m = re.search(rf"\b({_NAME})\s+(?:will|to)\s+(?:check|find out|confirm|answer)\b", s)
            if m:
                owner = m.group(1)
            self._add(QUESTION, s.rstrip("."), speaker, owner_raw=owner)
            return

        # Action patterns
        patterns = [
            # "Action: Priya to send the deck by Friday" / "TODO: ..."
            (r"^(?:action(?: item)?|todo|to-do)\s*:\s*(?:(?P<owner>" + _NAME + r")\s+(?:to|will)\s+)?(?P<task>.+)$", "high"),
            # "@Priya send the deck by Friday"
            (r"^@(?P<owner>" + _NAME + r")\s+(?P<task>.+)$", "high"),
            # "Priya will send ... by Friday" (owner must look like a person)
            (r"^(?P<owner>" + _NAME + r")\s+will\s+(?P<task>.+)$", "high"),
            # "Priya, can you send ...?" — a request, needs her confirmation
            (r"^(?P<owner>" + _NAME + r"),?\s+can you\s+(?P<task>.+?)\??$", "medium"),
            # "I will / I'll send ..."
            (r"^I(?:'ll|\s+will)\s+(?P<task>.+)$", "high"),
            # "We need to ..." / "Someone should ..." — deliberately unassigned
            (r"^(?:we need to|we should|someone should|somebody needs to)\s+(?P<task>.+)$", "medium"),
        ]
        for pattern, confidence in patterns:
            m = re.match(pattern, s, flags=re.IGNORECASE)
            if not m:
                continue
            owner_raw = m.groupdict().get("owner")
            if pattern.startswith("^I") and owner_raw is None:
                owner_raw = speaker
            if owner_raw is None and re.match(r"we\s+(need|should)\b", s, re.I):
                owner_raw = "we"
            if owner_raw and owner_raw.lower() in ("someone", "somebody"):
                owner_raw = None  # "we"/"the team" stay raw -> MA011 ambiguous owner
            # "Priya will ..." only counts if Priya is an attendee or a
            # capitalised name mid-sentence context; rules flag unknown owners.
            task, due_raw = _split_due(m.group("task").rstrip(".?"))
            if hedged:
                confidence = "low"
            self._add(ACTION, task, speaker, owner_raw=owner_raw,
                      due_raw=due_raw, confidence=confidence)
            return

    def run(self) -> list[Item]:
        for line in self.meeting["transcript"]:
            for sentence in _sentences(line["text"]):
                self._sentence(sentence, line["speaker"])
        return self.items
