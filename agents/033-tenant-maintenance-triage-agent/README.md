# Agent #33 — Tenant Maintenance Triage Agent

**Industry:** Real Estate & Construction · **Framework:** AG2 (AutoGen) · **Model:** open-source first (`mistral:7b` via Ollama, optional)

An AG2-style multi-agent conversation that triages a batch of tenant maintenance tickets: **Intake → SafetyScreener → TradeClassifier → PriorityScorer → HistoryChecker → Coordinator/Drafter**. Each role is a plain deterministic function over shared state, so every decision — **EMERGENCY_ESCALATE / DUPLICATE_OF_OPEN / NEEDS_INFO / ROUTE_TO_PROPERTY_MANAGER / VENDOR_CALLBACK / ROOT_CAUSE_REVIEW / DISPATCH_RECOMMENDED / SCHEDULE_RECOMMENDED** — comes with rule IDs, a transparent 0–100 priority score with factor breakdown, a P0–P4 band with SLA target, a full audit trail, a draft tenant update, and a draft work order. No API key, no model, CI-safe; an optional local open-source LLM only explains the findings afterwards and can never change a decision.

## Problem

Maintenance inboxes mix life-safety emergencies (gas smell, burst pipe) with light bulbs, duplicates of tickets already open, warranty callbacks that shouldn't be paid for twice, and rent questions that aren't maintenance at all. Triaging that with an LLM alone is non-deterministic and unauditable — exactly what you don't want when a missed gas leak or an auto-charged tenant is the failure mode. This agent splits the difference: a **conversation of specialist roles**, each owning deterministic checks, with **safety beating everything by construction** (an emergency outranks duplicate/needs-info routing) and **every dispatch or spend outcome a recommendation for a human approver**.

**Non-goals:** dispatching vendors, messaging tenants, or authorising payment (there is deliberately **no dispatch/send/payment tool**, and a test asserts no such surface exists); emergency response (it escalates to a human and drafts safety instructions — it does not call emergency services); legal/lease advice (tenant-responsibility items are flagged for human/lease review, **never auto-charged**); and inferring health information (an essential-service dependency is taken only as the tenant stated it — no diagnosis is inferred or stored).

## Architecture

```mermaid
flowchart LR
    A[Intake<br/>redact PII · MT002 unit<br/>MT003 vague · MT013 out of scope] --> B[SafetyScreener<br/>MT004 emergency 🚨<br/>MT005 habitability]
    B --> C[TradeClassifier<br/>9 trades, keyword<br/>MT006 tenant-resp. · MT014 unclassified]
    C --> D[PriorityScorer<br/>score 0-100 · P0-P4 + SLA<br/>MT012 dependency · MT015 age risk]
    D --> E[HistoryChecker<br/>MT001 duplicate · MT007 warranty<br/>MT011 repeat / root cause]
    E --> F[Coordinator / Drafter<br/>MT008 access · MT009 photos<br/>MT010 cost threshold · decision]
    F --> G{--ollama?}
    G -- yes --> H[LLM narrator<br/>mistral:7b local<br/>text only, post-decision]
    G -- no --> I[draft tenant update +<br/>draft work order + audit trail]
    H --> I
    I --> J[markdown report]
    I --> K[JSON report]
    I --> L[exit code]
```

| Role | Owns |
|---|---|
| Intake | Input validation, PII redaction (whitelist rebuild), MT002/MT003/MT013 |
| SafetyScreener | MT004 life-safety keywords (negation-aware), MT005 habitability |
| TradeClassifier | Trade + category, MT006 tenant-responsibility flag, MT014 unclassified |
| PriorityScorer | 0–100 score + P0–P4 band/SLA, MT012 dependency bump, MT015 SLA age risk |
| HistoryChecker | MT001 duplicate of open ticket, MT007 warranty callback, MT011 repeat issue |
| Coordinator/Drafter | MT008 access, MT009 photo evidence, MT010 cost approval, decision + drafts |

| Runner | Command | Dependencies |
|---|---|---|
| Dependency-free conversation runner (default, CI/mock mode) | `python -m maintenance_triage.cli samples/tickets.json` | **none — stdlib only** |
| Real AG2 `GroupChat` of `ConversableAgent`s | `python -m maintenance_triage.cli samples/tickets.json --ag2` | `pip install ag2` |

Honest note: the core is intentionally dependency-free so tests run anywhere with no installs and no keys. `src/maintenance_triage/ag2_adapter.py` wires the identical role functions as AG2 `ConversableAgent`s in a round-robin `GroupChat` (`register_reply` per role, `llm_config=False` so decisions stay deterministic) — but **AG2/autogen was not installed in the build environment, so the adapter was written against the documented API and not executed there**; the deterministic path is the tested one (34 tests), and `--ag2` without the package exits `2` with an install hint (verified). This is the production pattern for property operations: framework for orchestration/narration, deterministic rules for anything that gates safety, dispatch, or spend.

## Rules

Decision precedence: **EMERGENCY_ESCALATE** (MT004) > **DUPLICATE_OF_OPEN** (MT001) > **NEEDS_INFO** (MT002/MT003/MT008 blockers) > **ROUTE_TO_PROPERTY_MANAGER** (MT013) > **VENDOR_CALLBACK** (MT007) > **ROOT_CAUSE_REVIEW** (MT011) > **DISPATCH_RECOMMENDED** (band P0/P1) / **SCHEDULE_RECOMMENDED** (routine). **Warnings** (MT006, MT009, MT010, MT014, MT015) never block scheduling alone — they surface in the report. **Critical** findings (MT004) make the CLI exit `1`. Keyword matching is word-boundary based and negation-aware for safety patterns: *"no gas smell"* does not trigger MT004, a scheduled fire-alarm test is not a fire, and a real hazard next to a negated one still fires (all tested/eval'd).

| ID | Role | Check | Severity |
|---|---|---|---|
| MT001 | HistoryChecker | Duplicate of an open ticket (same unit + trade/category) | major |
| MT002 | Intake | Unit missing | major |
| MT003 | Intake | Description too short / vague | major |
| MT004 | SafetyScreener | Life-safety emergency keywords (gas, CO alarm, fire/smoke, sparking, burst pipe/flooding) | 🚨 critical |
| MT005 | SafetyScreener | Habitability-urgent (no heat/water/hot water, sewage backup, broken exterior lock) | major |
| MT006 | TradeClassifier | Possibly tenant-responsibility item (bulb, wipes clog, …) — flag for human, never auto-charge | warning |
| MT007 | HistoryChecker | Recent repair / warranty callback (same unit + appliance/trade, 90 days or under warranty) | major |
| MT008 | Coordinator | Access info missing for in-unit work (permission, availability, pets secured) | major |
| MT009 | Coordinator | No photo evidence for leak/damage | warning |
| MT010 | Coordinator | Estimate above approval threshold (default $500) | warning |
| MT011 | HistoryChecker | Repeat issue — 3rd same unit+category occurrence in 180 days, root-cause review | major |
| MT012 | PriorityScorer | Tenant-stated essential-service dependency (escalates one band) | major |
| MT013 | Intake | Out of scope — rent/lease/noise etc. → property manager | major |
| MT014 | TradeClassifier | Trade could not be classified | warning |
| MT015 | PriorityScorer | Open longer than the band's SLA target | warning |

Trades: plumbing, electrical, hvac, appliance, locksmith/security, pest, general/handyman, exterior/roofing, common-area. Exterior/common-area work skips the access check; a vague or out-of-scope ticket skips trade classification (audit trail shows `skipped`, never a guessed trade).

## Scoring

Transparent weighted score, 0–100, every factor explained in the report:

| Factor | Max | How |
|---|---|---|
| Safety / habitability | 40 | MT004 → 40, MT005 → 34, else trade base risk (4–12) |
| Tenant impact | 20 | Emergency 20, habitability 18, essential appliance 14, else trade base (4–12) |
| Damage risk | 15 | Emergency/active water-sewage-sparking 15, leak/damage 10, clog/pest 6, cosmetic 1 |
| Age | 10 | Open ≥7d → 10, ≥72h → 8, ≥24h → 6, ≥8h → 4, else 2 |
| Repeat history | 10 | MT011 repeat → 10, warranty callback → 7, one prior → 4 |
| Essential dependency | 5 | Tenant stated one (MT012) → 5 |

Bands: score ≥85 **P0** emergency (SLA 1h), ≥70 **P1** urgent (24h), ≥50 **P2** high (72h), ≥30 **P3** routine (7d), else **P4** planned (14d). Rule floors/bumps apply on top of the score band: MT004 floors at P0, MT005 floors at P1, and MT012 bumps one band (capped at P1) — so a no-heat ticket scoring 57 is still P1, and the report shows both the score and why the band is what it is. Ranking is deterministic: decision precedence, then score descending, then ticket ID.

Per ticket the Coordinator drafts a **tenant update** (no promised appointment time or cost — SLA wording is explicitly a target to be confirmed; emergency drafts tell the tenant to leave and call emergency services/utility for gas/fire/CO) and a **work order** (scope, access notes, photo count, estimate, `cost_approval_required` from MT010, `human_approval_required: true`, status `DRAFT — not dispatched`).

## Quickstart

Mock mode (no key, no model, no installs — Python 3.10+):

```bash
cd agents/033-tenant-maintenance-triage-agent
PYTHONPATH=src python3 -m maintenance_triage.cli samples/tickets.json
PYTHONPATH=src python3 -m maintenance_triage.cli samples/tickets.json --format json -o report.json
```

Exit code is `1` when any ticket is EMERGENCY_ESCALATE or carries a critical finding (add `--strict` to also fail on NEEDS_INFO / DUPLICATE_OF_OPEN) — usable as an intake gate in CI/cron. Malformed input and `--ag2` without the package exit `2`.

With real AG2 (identical roles; decisions stay deterministic):

```bash
python3 -m venv .venv && .venv/bin/pip install ag2
PYTHONPATH=src .venv/bin/python -m maintenance_triage.cli samples/tickets.json --ag2
```

With a local open-source model (optional plain-language explanations):

```bash
ollama pull mistral:7b
PYTHONPATH=src python3 -m maintenance_triage.cli samples/tickets.json --ollama
```

Tests + evals:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests   # 34 tests
```

Input shape: `{"reference_time", "policy": {"approval_threshold_usd", …}, "tickets": [...], "open_tickets": [...], "repair_history": [...]}` — see [`samples/tickets.json`](samples/tickets.json).

## Demo

`samples/tickets.json` is a fully synthetic batch (fictional units, no personal data): 13 tickets with seeded findings covering **all 15 rules**. Committed output in [`demo/`](demo/) was generated by actually running the CLI (exit code `1`):

| | Count |
|---|---|
| Tickets | 13 |
| 🚨 EMERGENCY_ESCALATE | 1 |
| ♻️ DUPLICATE_OF_OPEN | 1 |
| 🛠️ NEEDS_INFO | 3 |
| 🏢 ROUTE_TO_PROPERTY_MANAGER | 1 |
| ↩️ VENDOR_CALLBACK | 1 |
| 🔍 ROOT_CAUSE_REVIEW | 1 |
| 🚐 DISPATCH_RECOMMENDED | 1 |
| 🗓️ SCHEDULE_RECOMMENDED | 4 |

Excerpt from [`demo/demo_report.md`](demo/demo_report.md):

> ## T-001 — unit 4B
>
> **Decision:** 🚨 EMERGENCY_ESCALATE · **Band:** P0 (emergency, SLA target 1h) · **Score:** 77/100 · **Trade:** plumbing · **Category:** gas-odor
>
> - **MT004 [critical] Life-safety emergency keywords** (SafetyScreener)
>   - evidence: `emergency keyword(s) — gas: gas smell, rotten egg`
>   - next step: Escalate to on-call human now; tenant safety instructions in draft. Agent does not call emergency services.

T-002 (no heat, score 57) is floored to P1/DISPATCH_RECOMMENDED by MT005; T-011 (refrigerator, tenant-stated essential-service dependency) is bumped P3→P2 by MT012. Every ticket carries an audit trail of all 15 checks, pass/fail/skipped, e.g. `T-001: MT001 ✓ · MT002 ✓ · … · MT015 ✓`, and the report opens with the role-conversation transcript.

## Evals

22 cases in [`evals/eval_cases.json`](evals/eval_cases.json) — each is a runnable mini-dataset with expected decision + exact rule IDs (and rules that must *not* fire where useful), executed by the test suite; together they cover all 15 rules:

| Case | Expected |
|---|---|
| emergency-gas | EMERGENCY · MT004 · P0 |
| negation-no-gas-smell | SCHEDULE · no rules (MT004 must not fire) |
| emergency-beats-duplicate / emergency-beats-needs-info | EMERGENCY · MT001+MT004 / MT002+MT004 |
| duplicate-of-open | DUPLICATE · MT001 |
| missing-unit / vague-description | NEEDS_INFO · MT002 / MT003 (not MT014) |
| habitability-no-water | DISPATCH · MT005 · P1 |
| tenant-responsibility-bulb / -wipes | SCHEDULE · MT006 (never auto-charged) |
| warranty-callback | VENDOR_CALLBACK · MT007 |
| missing-access | NEEDS_INFO · MT008 |
| missing-photo-leak | SCHEDULE · MT009 (warning) |
| cost-above-threshold | SCHEDULE · MT010 + cost-approval flag |
| repeat-root-cause | ROOT_CAUSE_REVIEW · MT011 |
| essential-dependency | SCHEDULE · MT012 · band P2 |
| out-of-scope-rent | ROUTE_TO_PROPERTY_MANAGER · MT013 (not MT014) |
| unclassified-trade | SCHEDULE · MT014 |
| sla-age-risk | SCHEDULE · MT015 |
| clean-routine | SCHEDULE · no findings |
| needs-info-beats-out-of-scope | NEEDS_INFO · MT002+MT013 |
| callback-beats-root-cause | VENDOR_CALLBACK · MT007+MT011 |

## Guardrails & failure modes

- **Recommendations only, ever.** There is no dispatch, tenant-messaging, or payment surface — no SMTP/API client, and a test scans the package for dispatch/send/notify/charge/pay function definitions and network imports (the only network code is the Ollama client, to localhost). A human approves any dispatch and any spend, including for emergencies (the agent escalates and drafts; the on-call human acts).
- **Safety beats routing.** MT004 is checked before duplicate/needs-info/out-of-scope routing (tested + eval'd), and emergency drafts carry leave/call-emergency-services/utility instructions specific to the hazard (gas/CO, fire/electrical, water).
- **No auto-charge, no lease advice.** MT006 only flags possibly tenant-responsibility items for human/lease review; no charge object exists anywhere in the output (tested).
- **Privacy by construction.** Tickets are rebuilt from a field whitelist at intake — tenant names/emails/phones in the input are dropped (count reported, values never echoed), and email/phone-shaped strings inside descriptions are scrubbed (tested with planted fake PII, kept in tests only, not samples). The LLM narrator receives only ticket IDs, decisions, bands, scores, and rule titles (tested).
- **No health inference.** `essential_service_dependency` is a tenant-stated boolean that only bumps priority; no diagnosis is inferred, requested, or stored.
- **LLM cannot decide.** The Ollama narrator runs *after* the Coordinator fixes decisions, returns text only, and skips gracefully if Ollama is absent (tested, and verified live: `--ollama` with no server reports `skipped` and decisions/scores are unchanged).
- **Auditability:** every check logs pass/fail/skipped with rule ID, role, evidence, and a concrete next step; score factors explain themselves; the JSON report is the audit record.
- **Known limits:** keyword classification is only as good as its phrase tables (novel phrasings land in MT014 for human triage rather than a guessed trade; negation handling covers simple cases like "no gas smell", not sarcasm or double negatives); duplicate/repeat matching is exact on unit + category/trade (fuzzy matching belongs upstream); warranty/repeat windows and the approval threshold are policy inputs to tune per portfolio, not legal determinations; SLA targets are response targets, not habitability-law compliance. Malformed input fails loudly (`ValueError`, CLI exit `2`) rather than silently passing a batch.

## What this demonstrates

Production agent design for property operations: AG2 conversation roles with a deterministic core, safety-first precedence that outranks routing convenience, transparent priority scoring a coordinator can argue with, warranty/repeat history checks that stop paying twice for the same repair, privacy-preserving intake, human-in-the-loop by construction, and evals that run in CI with zero dependencies — the same pattern I'd ship behind a real property-management system, with the JSON input swapped for PMS connectors and the drafts handed to the existing dispatch workflow.

---

Part of [100 Agentic AI Projects](../../README.md) — Agent #33 of 100.
