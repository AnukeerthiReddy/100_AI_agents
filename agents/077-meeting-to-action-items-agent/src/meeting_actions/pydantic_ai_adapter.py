"""Real Pydantic AI integration: typed LLM proposals, deterministic rules.

With ``--pydantic-ai`` a Pydantic AI ``Agent`` (local ``phi4-mini`` via
Ollama's OpenAI-compatible endpoint — no paid API key) reads the *redacted*
transcript and returns a schema-validated ``MeetingExtraction``. Those items
enter the pipeline as ``source="llm-proposal"`` and must pass the exact same
MA001-MA015 rules as deterministic extractions; an LLM proposal can never be
READY_TO_TRACK without human confirmation. If the model invents an owner who
wasn't in the meeting, MA004 fires — that is the point of the design.

Honest status: this adapter was executed in the build environment against
Pydantic AI's ``TestModel`` (schema + validation pipeline verified, see
tests). A live Ollama run needs a local server with ``phi4-mini`` pulled.
"""
from __future__ import annotations

from .extract import parse_due
from .models import Item
from datetime import date

INSTRUCTIONS = (
    "Extract decisions, action items, open questions, and blockers from the "
    "meeting transcript. Only name owners who are listed attendees. Only "
    "give a due_date (ISO) when a concrete date is stated; otherwise leave "
    "it null and put the stated timing in due_raw. Never invent owners, "
    "dates, or tasks that are not in the transcript."
)


def _models():
    from pydantic import BaseModel, Field

    class ProposedItem(BaseModel):
        kind: str = Field(description="decision | action | question | blocker")
        text: str
        owner: str | None = None
        due_date: str | None = Field(default=None, description="ISO date or null")
        due_raw: str | None = None

    class MeetingExtraction(BaseModel):
        items: list[ProposedItem]

    return ProposedItem, MeetingExtraction


def build_agent(model=None, model_name: str = "phi4-mini",
                base_url: str = "http://localhost:11434/v1"):
    """Pydantic AI Agent with typed output; Ollama by default."""
    from pydantic_ai import Agent

    _, MeetingExtraction = _models()
    if model is None:
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        model = OpenAIChatModel(
            model_name,
            provider=OpenAIProvider(base_url=base_url, api_key="ollama"))
    return Agent(model, output_type=MeetingExtraction, instructions=INSTRUCTIONS)


def proposals_to_items(extraction, meeting: dict) -> list[Item]:
    """Convert schema-validated proposals to Items for the rule pipeline."""
    meeting_date = date.fromisoformat(meeting["date"])
    attendees = [a["name"] for a in meeting["attendees"]]
    items: list[Item] = []
    for n, p in enumerate(extraction.items, start=1):
        kind = p.kind if p.kind in ("decision", "action", "question", "blocker") else "action"
        owner = p.owner if p.owner in attendees else None
        due_iso, _ = parse_due(p.due_raw, meeting_date) if p.due_raw else (None, None)
        items.append(Item(
            item_id=f"{meeting['id']}-L{n:02d}", kind=kind, text=p.text,
            speaker="(llm proposal)", owner=owner, owner_raw=p.owner,
            due_date=p.due_date or due_iso, due_raw=p.due_raw,
            confidence="medium", source="llm-proposal"))
    return items


def run_pydantic_ai(meeting: dict, model=None) -> list[Item]:
    agent = build_agent(model=model)
    attendees = ", ".join(a["name"] for a in meeting["attendees"])
    transcript = "\n".join(
        f"{line['speaker']}: {line['text']}" for line in meeting["transcript"])
    prompt = (f"Meeting date: {meeting['date']}\nAttendees: {attendees}\n\n"
              f"Transcript:\n{transcript}")
    result = agent.run_sync(prompt)
    return proposals_to_items(result.output, meeting)
