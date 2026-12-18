# Agent #77 — Meeting-to-Action-Items Agent

**Industry:** Legal, HR & Operations · **Framework:** Pydantic AI · **Model:** open-source first (`phi4-mini` via Ollama, optional)

Turns a meeting transcript into **decisions, action items, open questions, and blockers** — each with an owner, a real due date, a status (**READY_TO_TRACK / NEEDS_OWNER / NEEDS_DUE_DATE / NEEDS_CONFIRMATION / DUPLICATE_OF_OPEN / BLOCKED**), rule IDs, and an audit trail — plus a **draft follow-up message** and **draft tracker rows**. Extraction is deterministic by default (no API key, no model, CI-safe); optionally, a real **Pydantic AI** agent with typed structured output proposes extractions from a local Ollama model, and those proposals must pass the exact same validation rules before a human ever sees them as trackable.

## Problem

Meeting notes fail in predictable ways: "we need to book interviews" (who is *we*?), "I'll look into it soon" (what, by when?), a task assigned to someone who wasn't in the room, a duplicate of work already tracked, a decision quietly reversed ten minutes later. An LLM summariser papers over all of that with fluent text — and invents owners and dates to fill the gaps. This agent does the opposite: **it refuses to guess**. Vague timing stays vague (flagged, never converted to a date), collective owners stay unassigned, unknown people stay unknown, and every gap is a named rule with a next step. What comes out is a draft a human can approve in one pass — nothing is sent, assigned, or tracked by the agent.

**Non-goals:** sending follow-ups, creating tickets, or assigning work (there is deliberately **no send/assign/ticket tool**, and a test scans the package for one); transcribing audio (input is an existing transcript); judging whether a decision was *wise*; and inferring anything about attendees beyond what they said.

## Architecture

```mermaid
flowchart LR
    A[Transcript JSON<br/>whitelist + PII scrub] --> B{--pydantic-ai?}
    B -- no --> C[Deterministic extractor<br/>decisions · actions<br/>questions · blockers]
    B -- yes --> D[Pydantic AI Agent<br/>typed MeetingExtraction<br/>phi4-mini via Ollama]
    D --> E[LLM proposals<br/>source=llm-proposal]
    C --> F[Rule validator<br/>MA001-MA015]
    E --> F
    F --> G[Status + readiness score<br/>0-100 with factors]
    G --> H[draft follow-up<br/>not sent]
    G --> I[draft tracker rows<br/>not created]
    G --> J{--ollama?}
    J -- yes --> K[LLM narrator<br/>IDs/statuses only]
    J -- no --> L[markdown / JSON report<br/>+ exit code]
    K --> L
```

| Runner | Command | Dependencies |
|---|---|---|
| Dependency-free extractor (default, CI/mock mode) | `python -m meeting_actions.cli samples/meetings.json` | **none — stdlib only** |
| Real Pydantic AI typed extraction | `... --pydantic-ai` | `pip install 'pydantic-ai-slim[openai]'` + local Ollama `phi4-mini` |

Honest note: the core is intentionally dependency-free so tests run anywhere with no installs and no keys. `src/meeting_actions/pydantic_ai_adapter.py` is a real Pydantic AI `Agent` with a Pydantic `MeetingExtraction` output type, pointed at Ollama's OpenAI-compatible endpoint (`phi4-mini`, `api_key="ollama"` — no paid key). **The adapter was executed in the build environment against Pydantic AI's `TestModel`** (schema validation + the full MA-rule pipeline on its proposals, including catching an invented owner — see `TestPydanticAiAdapter`); a live Ollama run needs a local server with `phi4-mini` pulled, and without one `--pydantic-ai` exits `2` with the connection error (verified). This is the production pattern: typed LLM proposals, deterministic validation, human approval.

## Rules

An action is **READY_TO_TRACK** only with a resolved attendee owner, a concrete due date, a verifiable deliverable, and no duplicate/blocker/hedge flags. Requests ("Sam, can you…?") and LLM proposals are **NEEDS_CONFIRMATION** even when otherwise clean — a request is not a commitment. Relative dates resolve against the meeting date ("by Friday", "next Friday" = Friday of next week, "in 3 days", "Jan 5" said in December rolls to next year); vague timing ("soon", "ASAP", "next week") is flagged by MA003 and **never guessed into a date**.

| ID | Check | Severity |
|---|---|---|
| MA001 | Action has no owner | major |
| MA002 | Action has no due date | major |
| MA003 | Due timing vague/unparseable — no date guessed | major |
| MA004 | Owner not a (unique) attendee — unknown or ambiguous first name | major |
| MA005 | Duplicates an already-open action (token similarity ≥ 0.7) | major |
| MA006 | Decision reversed/conflicting within the meeting | major |
| MA007 | Task vague — "look into it", no concrete deliverable | warning |
| MA008 | Sensitive content redacted at intake | warning |
| MA009 | Decision has no owner to communicate/implement it | warning |
| MA010 | Open question has no owner to answer it | major |
| MA011 | Collective owner ("we" / "the team") — not a person | major |
| MA012 | Action blocked / waiting on a stated dependency | major |
| MA013 | Due date is before the meeting date | warning |
| MA014 | Speaker not in the attendee list | warning |
| MA015 | Commitment hedged ("maybe", "if time", "try to") | warning |

Status precedence: **DUPLICATE_OF_OPEN** > **BLOCKED** > **NEEDS_OWNER** (MA001/MA004/MA011) > **NEEDS_DUE_DATE** (MA002/MA003/MA013) > **NEEDS_CONFIRMATION** (MA007/MA015, requests, LLM proposals) > **READY_TO_TRACK**.

**Readiness score** (0–100, every factor explained): actions ready to track (50) + actions with a named owner (20) + actions with a real due date (20) + decisions/questions settled (10). Bands: ≥80 READY, ≥55 MOSTLY_READY, ≥30 NEEDS_WORK, else NOT_TRACKABLE.

## Quickstart

Mock mode (no key, no model, no installs — Python 3.10+):

```bash
cd agents/077-meeting-to-action-items-agent
PYTHONPATH=src python3 -m meeting_actions.cli samples/meetings.json
PYTHONPATH=src python3 -m meeting_actions.cli samples/meetings.json --format json -o report.json
```

Exit code is `1` when any action is not READY_TO_TRACK (add `--strict` to fail on any finding) — usable as a notes-quality gate in CI/cron. Malformed input and unavailable optional integrations exit `2`.

With real Pydantic AI + a local open-source model (typed proposals, same rules):

```bash
ollama pull phi4-mini
python3 -m venv .venv && .venv/bin/pip install 'pydantic-ai-slim[openai]'
PYTHONPATH=src .venv/bin/python -m meeting_actions.cli samples/meetings.json --pydantic-ai
```

Optional narrator only (deterministic extraction, LLM summarises statuses):

```bash
PYTHONPATH=src python3 -m meeting_actions.cli samples/meetings.json --ollama
```

Tests + evals:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests   # 19 tests
```

Input shape: `{"meetings": [{"id", "title", "date", "attendees": [{"name", "role"}], "transcript": [{"speaker", "text"}], "existing_open_actions": [...]}]}` — see [`samples/meetings.json`](samples/meetings.json). A single meeting object or a bare list also works.

## Demo

`samples/meetings.json` is fully synthetic (fictional people/meetings): M-101 is a messy launch sync seeding **all 15 rules**, M-102 is a clean meeting scoring 100/100. Committed output in [`demo/`](demo/) was generated by actually running the CLI (exit code `1`):

| M-101 (readiness 43/100, NEEDS_WORK) | Count |
|---|---|
| Decisions (1 ready, 1 reversed → MA006) | 2 |
| Actions | 11 |
| ✅ READY_TO_TRACK | 2 |
| 👤 NEEDS_OWNER (collective / missing / unknown / non-attendee speaker) | 4 |
| 📅 NEEDS_DUE_DATE (vague "soon" / past date) | 2 |
| ❓ NEEDS_CONFIRMATION (a request, not a commitment) | 1 |
| ♻️ DUPLICATE_OF_OPEN | 1 |
| ⛔ BLOCKED | 1 |
| Open questions / blockers | 2 / 1 |

Excerpt from [`demo/demo_report.md`](demo/demo_report.md):

> ### 📅 M-101-07 [action] NEEDS_DUE_DATE
> Maybe look into it
> _owner: Sam Ortiz · due: — (stated: soon) · speaker: Sam Ortiz · confidence: low_
> - **MA003 [major] Due timing is vague or unparseable — no date guessed**
> - **MA007 [warning] Task is vague — no concrete deliverable**
> - **MA015 [warning] Commitment is hedged — needs explicit confirmation**

Every item carries an audit trail of the checks run on it, e.g. `MA014 ✓ · MA008 ✓ · MA011 ✓ · MA001 ✓ · …`, and each meeting ends with the draft follow-up (marked DRAFT, owners/dates shown as TBD where unresolved — never filled in).

## Evals

22 cases in [`evals/eval_cases.json`](evals/eval_cases.json) — each is a runnable mini-meeting with expected kind/status/rule IDs (and rules that must *not* fire, owner, and due date where useful), executed by the test suite; together they cover all 15 rules:

| Case | Expected |
|---|---|
| ready-self-commit | READY · Priya Nair · 2026-12-18 |
| request-needs-confirmation | NEEDS_CONFIRMATION · owner resolved |
| todo-no-owner-no-date | NEEDS_OWNER · MA001+MA002 |
| owner-no-date / vague-soon-never-guessed | NEEDS_DUE_DATE · MA002 / MA003 (not MA002) |
| collective-we-owner | NEEDS_OWNER · MA011 |
| unknown-owner / ambiguous-first-name | NEEDS_OWNER · MA004 |
| duplicate-of-open | DUPLICATE_OF_OPEN · MA005 |
| blocked-by-dependency | BLOCKED · MA012 |
| hedged-and-vague | MA003+MA007+MA015 |
| decision-with-owner / decision-reversal | READY / MA006+MA009 |
| open-question-no-owner / -owned | MA010 / no MA010 |
| past-due-date | MA013 |
| redacted-email-still-ready | READY · MA008 |
| speaker-not-attendee | MA014+MA004 |
| next-friday / in-three-days / january-rollover | 2026-12-25 / 2026-12-20 / 2027-01-05 |
| at-mention-owner | READY · @Priya resolved |

## Guardrails & failure modes

- **Drafts only, ever.** There is no send, assign, or ticket-creation surface — no SMTP/API client, and a test scans the package for `send*`/`assign*`/`create_ticket*`/`notify*` definitions and network imports (the only network code is the Ollama client, to localhost). Draft tracker rows carry `human_approval_required: true` and `state: DRAFT — not created in any tracker`.
- **Never invents owners or dates.** Unresolved owners/dates are `null` in JSON and `TBD` in drafts (tested); vague timing is flagged, not converted; an LLM proposal naming a non-attendee fires MA004 exactly like a transcript line would (tested with `TestModel`).
- **Requests ≠ commitments, proposals ≠ facts.** "Can you…?" and every LLM proposal land in NEEDS_CONFIRMATION until the named human says yes.
- **Privacy by construction.** Meetings are rebuilt from a field whitelist at intake — attendee emails/phones and extra fields are dropped (count reported, values never echoed), and email/phone/ID/secret-shaped strings in transcript text are scrubbed before extraction, reporting, or any LLM call (tested with planted fake PII, kept in tests only). The narrator receives only item IDs, kinds, statuses, and rule IDs (tested); the Pydantic AI extractor receives only the already-redacted transcript.
- **Auditability:** every check logs pass/fail with rule ID, evidence, and a concrete next step; readiness factors explain themselves; the JSON report is the audit record.
- **Known limits:** extraction is pattern-based — novel phrasings ("Priya's got the deck, right?") are missed rather than guessed, which is why the Pydantic AI proposal path exists behind the same rules; duplicate/blocker matching is token similarity, not semantics; "next Friday" follows the next-week convention stated above; reversal detection keys on explicit language, not subtle disagreement. Malformed input fails loudly (`ValueError`, CLI exit `2`) rather than silently producing empty notes.

## What this demonstrates

Production agent design for operations: Pydantic AI typed structured output where an LLM helps, deterministic rules where correctness matters, refusal-to-guess as a feature, duplicate/blocker/reversal checks that stop real meeting failure modes, privacy-preserving intake, human-in-the-loop by construction, and evals that run in CI with zero dependencies — the same pattern I'd ship behind a real meeting-notes product, with the JSON input swapped for a transcription connector and the drafts handed to the team's existing tracker.

---

Part of [100 Agentic AI Projects](../../README.md) — Agent #77 of 100.
