# Agent #81 — Lead Research & Enrichment Agent

**Industry:** Sales, Marketing & Support · **Framework:** LangGraph · **Model:** open-source first (`llama3.1:8b` via Ollama, optional)

A LangGraph-style agent that researches a batch of leads against an ICP (ideal customer profile), enriches them from **local** sources with per-field provenance, scores fit + intent transparently, applies compliance gates, and returns **QUALIFIED_FOR_HUMAN_REVIEW / NURTURE / NEEDS_DATA / DISQUALIFIED / SUPPRESSED_DO_NOT_CONTACT** per lead with rule IDs, a score breakdown, a research brief for qualified leads, and a full audit trail. Deterministic rules make every decision (no API key, no model, CI-safe); an optional local open-source LLM only explains the findings in plain language afterwards.

## Problem

Lead lists are usually a mess: duplicates, personal email addresses, contacts who left the company, stale firmographics, no recorded lawful basis — and, worst, people who already opted out sitting next to perfect-fit accounts. Scoring that list with an LLM alone is non-deterministic and unauditable, and a naive "highest score first" queue will happily surface a suppressed lead. This agent splits the difference: a **graph of specialist nodes** (intake → enrich → verify → score → compliance → route), each owning deterministic checks, with **compliance beating score by construction** and an **optional LLM narrator** that can never change a decision.

**Non-goals:** web scraping or external enrichment APIs (input is structured JSON with local synthetic sources — swapping in a licensed provider is an upstream connector's job), sending outreach of any kind (there is deliberately **no send/outreach tool**, and a test asserts no such surface exists), personal-data enrichment beyond the business fields provided, and inferring sensitive attributes (age, gender, ethnicity, health, politics, …) — presence of such a field is flagged and refused (LR017), never scored. A human reviews every qualified lead and approves any outreach; the brief is a draft. Whether outreach is lawful (CAN-SPAM, GDPR/ePrivacy, …) depends on the operator's lawful basis and jurisdiction — LR007 flags a missing basis flag, but recording and honouring a real basis is the operator's responsibility, not something this agent can certify.

## Architecture

```mermaid
flowchart LR
    A[Intake & Dedupe<br/>LR001 duplicate] --> B[Enrich<br/>provenance + confidence<br/>LR009 source conflict]
    B --> C[Verify<br/>LR002 domain · LR003 email<br/>LR004 mismatch · LR008 stale]
    C --> D[Score<br/>ICP fit + intent, 0-100<br/>LR010-LR016]
    D --> E[Compliance<br/>LR005 personal email<br/>LR006 suppression · LR007 lawful basis<br/>LR017 sensitive-attribute refusal]
    E --> F[Route / Coordinator<br/>SUPPRESSED &gt; NEEDS_DATA &gt;<br/>DISQUALIFIED &gt; score bands]
    F --> G{--ollama?}
    G -- yes --> H[LLM narrator<br/>llama3.1:8b local<br/>text only, post-decision]
    G -- no --> I[research briefs + audit trail]
    H --> I
    I --> J[markdown report]
    I --> K[JSON report]
    I --> L[exit code]
```

Each node is a plain `state -> state` function over a shared `ResearchState`. That gives two interchangeable runners:

| Runner | Command | Dependencies |
|---|---|---|
| Dependency-free graph runner (default, CI/mock mode) | `python -m lead_research.cli samples/leads.json` | **none — stdlib only** |
| Real LangGraph `StateGraph` | `python -m lead_research.cli samples/leads.json --langgraph` | `pip install langgraph` |

Honest note: the core is intentionally dependency-free so tests run anywhere with no installs and no keys. `src/lead_research/langgraph_adapter.py` wires the identical nodes into a real LangGraph `StateGraph` (`add_node`/`add_edge`, `START`/`END`) — but **LangGraph was not installed in the build environment, so the adapter was written against the documented API and not executed there**; the deterministic path is the tested one (33 tests), and `--langgraph` without the package exits `2` with an install hint (verified). This is the production pattern for sales-ops workflows: framework for orchestration/narration, deterministic rules for anything that gates contacting a person.

## Rules

Routing precedence: **SUPPRESSED** (LR006) first, then **NEEDS_DATA** blockers (LR001–LR005, LR007, LR016, LR017), then hard ICP **DISQUALIFIED** (LR010–LR012), then score bands (≥ `min_score` QUALIFIED, ≥ `nurture_score` NURTURE, below that DISQUALIFIED). **Warnings** (LR008, LR009, LR013–LR015) never block qualification alone — they surface in the report. **Critical** findings (LR006, LR007, LR017) make the CLI exit `1`.

| ID | Node | Check | Severity |
|---|---|---|---|
| LR001 | Intake | Duplicate lead (same email, or same domain + title + contact) | major |
| LR002 | Verify | Company domain missing — nothing to enrich/verify against | major |
| LR003 | Verify | Email missing or malformed | major |
| LR004 | Verify | Email domain ≠ company domain (contact may have left) | major |
| LR005 | Compliance | Personal email domain (gmail/yahoo/…) | major |
| LR006 | Compliance | On suppression / do-not-contact list (domain or email) | 🚨 critical |
| LR007 | Compliance | No consent / lawful-basis flag recorded | 🚨 critical |
| LR008 | Verify | Newest enrichment older than ICP max age | warning |
| LR009 | Enrich | Enrichment sources disagree (higher-confidence value used, flagged) | warning |
| LR010 | Score | Industry outside ICP (hard disqualifier) | major |
| LR011 | Score | Employee count outside ICP band (hard disqualifier) | major |
| LR012 | Score | Region outside ICP (hard disqualifier) | major |
| LR013 | Score | No ICP tech keyword in known stack | warning |
| LR014 | Score | Weak or no recent intent signal | warning |
| LR015 | Score | Contact title not in target set | warning |
| LR016 | Score | Low data completeness (<70%) or source confidence (<0.6) | major |
| LR017 | Compliance | Sensitive attribute present — excluded, inference refused | 🚨 critical |

Hard ICP rules fire only on **known** values: an unknown industry scores 0 and routes via completeness (LR016), never as an assumed mismatch. Title/tech matching is word-boundary based (`cto` does not match "Dire**cto**r" — an eval caught that).

## Scoring

Transparent weighted score, 0–100, every factor explained with its source field in the report:

| Factor | Max | How |
|---|---|---|
| Industry | 15 | Enriched industry in ICP target list |
| Size band | 10 | Employee count inside ICP band |
| Region | 10 | Enriched region in ICP region list |
| Tech fit | 20 | ICP tech keywords matched: 1 → 10, 2 → 16, 3+ → 20 |
| Title relevance | 20 | Target title → 20; senior-but-not-target → 10; else 0 |
| Intent | 20 | Strongest signal × recency decay (≤14d ×1.0, ≤30d ×0.8, ≤60d ×0.5, ≤90d ×0.3, older ×0.1) |
| Completeness | 5 | Share of 9 key fields present |

Enrichment merge: lead-supplied fields carry confidence 0.6; registry/tech rows carry their own. On disagreement the higher-confidence value wins and LR009 flags it — nothing is silently overwritten, and per-field provenance (source + confidence) is in the JSON report. Ranking is deterministic: decision priority, then score descending, then lead ID.

For each qualified lead the route node drafts a **research brief** — why it fits (top score factors), intent signals, and suggested human talking points — with every line citing the source field it came from. No facts are invented; if the data doesn't say it, the brief doesn't either.

## Quickstart

Mock mode (no key, no model, no installs — Python 3.10+):

```bash
cd agents/081-lead-research-and-enrichment-agent
PYTHONPATH=src python3 -m lead_research.cli samples/leads.json
PYTHONPATH=src python3 -m lead_research.cli samples/leads.json --format json -o report.json
```

Exit code is `1` when any lead is SUPPRESSED or carries a compliance-critical finding (add `--strict` to also fail on NEEDS_DATA / DISQUALIFIED) — usable as a pre-outreach gate in CI/cron. Malformed input and `--langgraph` without the package exit `2`.

With real LangGraph (identical nodes; decisions stay deterministic):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m lead_research.cli samples/leads.json --langgraph
```

With a local open-source model (optional plain-language explanations):

```bash
ollama pull llama3.1:8b
PYTHONPATH=src python3 -m lead_research.cli samples/leads.json --ollama
```

Tests + evals:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests   # 33 tests
```

## Demo

`samples/leads.json` is a fully synthetic batch (fictional companies, contact pseudonyms, `example.com` domains, local synthetic registry/tech/intent/suppression sources): 12 leads with seeded findings covering **all 17 rules**. Committed output in [`demo/`](demo/) was generated by actually running the CLI (exit code `1`):

| | Count |
|---|---|
| Leads | 12 |
| ✅ QUALIFIED_FOR_HUMAN_REVIEW | 3 |
| 🌱 NURTURE | 1 |
| 🛠️ NEEDS_DATA | 6 |
| ⛔ DISQUALIFIED | 1 |
| 🚨 SUPPRESSED_DO_NOT_CONTACT | 1 |

Excerpt from [`demo/demo_report.md`](demo/demo_report.md) — note the suppressed lead has the **highest score in the batch (98.0)** and is still routed last, do-not-contact:

> ## LEAD-003 — Carebridge Health (fictional) (carebridge-health.example.com)
>
> **Decision:** 🚨 SUPPRESSED_DO_NOT_CONTACT · **Score:** 98.0/100 · **Title:** CTO
>
> - **LR006 [critical] Suppressed / do-not-contact** — Lead is on the suppression / do-not-contact list
>   - evidence: `matched suppression_list by company domain`
>   - next step: Do not contact. Keep on the suppression list; no override without documented consent.

LEAD-009 qualifies at 87.0 with two warnings (stale enrichment + source conflict) — warnings surface without blocking. Every lead carries an audit trail of all 17 checks, pass/fail/skipped, e.g. `LEAD-001: LR001 ✓ · LR002 ✓ · … · LR017 ✓`.

## Evals

24 cases in [`evals/eval_cases.json`](evals/eval_cases.json) — each is a runnable mini-dataset with expected decision + exact rule IDs (and rules that must *not* fire where useful), executed by the test suite; together they cover all 17 rules:

| Case | Expected |
|---|---|
| clean-qualified / enrichment-fills-missing-fields | QUALIFIED |
| suppressed-perfect-fit / suppressed-by-email | SUPPRESSED · LR006 |
| duplicate-lead | NEEDS_DATA · LR001 (first copy clean) |
| missing-domain | NEEDS_DATA · LR002 (not LR004) |
| invalid-email | NEEDS_DATA · LR003 (not LR004/LR005) |
| domain-mismatch / personal-email | NEEDS_DATA · LR004 / LR005 |
| missing-consent | NEEDS_DATA · LR007 |
| stale-enrichment / source-conflict | QUALIFIED · LR008 / LR009 (warnings) |
| industry-mismatch / size-out-of-band / region-mismatch | DISQUALIFIED · LR010 / LR011 / LR012 |
| no-tech-fit / weak-intent / title-not-target (warnings) | QUALIFIED · LR013 / LR014 / LR015 |
| low-completeness | NEEDS_DATA · LR016 |
| sensitive-attribute-refused | NEEDS_DATA · LR017 |
| nurture-mid-score | NURTURE · LR015 |
| low-score-disqualified | DISQUALIFIED · LR013+LR014+LR015 |
| needs-data-beats-hard-disqualify | NEEDS_DATA · LR007+LR010 |
| suppressed-beats-needs-data | SUPPRESSED · LR006+LR007 |

## Guardrails & failure modes

- **No outreach, ever.** There is no sending tool, no SMTP/API client, and a test scans the package for any such surface. Output is a research brief + routing recommendation; a human approves any contact, including for qualified leads.
- **Compliance beats score.** Suppression is checked before every score band (tested + eval'd: the demo's highest-scoring lead is suppressed). Missing lawful basis and sensitive attributes are compliance-critical and fail the CLI gate.
- **No sensitive inference.** Sensitive-attribute fields are detected by name at intake, their values dropped immediately, never echoed in reports, scored, or briefed (tested — the planted value appears in neither report). An ICP that targets a sensitive attribute is rejected outright.
- **Contact-detail minimization.** Reports print lead ID, company, title, and domain — never contact names or email addresses (tested against every sample lead). The LLM narrator receives only lead IDs, decisions, scores, and rule titles (tested).
- **LLM cannot decide.** The Ollama narrator runs *after* routing fixes decisions, returns text only, and skips gracefully if Ollama is absent (tested, and verified live: `--ollama` with no server reports `skipped` and decisions/scores are unchanged).
- **Auditability:** every check logs pass/fail/skipped with rule ID, node, evidence, and a concrete next step; score factors cite their source fields; enrichment provenance is per-field. The JSON report is the audit record.
- **Known limits:** enrichment quality is only as good as the local sources fed in (stale/conflicting data is flagged, not fixed); email checks are format/domain-shape only (no mailbox verification — that needs a provider and its own consent basis); intent strength/recency weights are heuristics to tune per funnel, not calibrated probabilities; duplicate detection is exact-match on email or domain+title+contact (fuzzy matching belongs upstream); lawful-basis presence is a flag check, not a legal determination. Malformed input fails loudly (`ValueError`, CLI exit `2`) rather than silently passing a batch.

## What this demonstrates

Production agent design for sales operations: LangGraph node ownership with a deterministic core, enrichment provenance/conflict handling, transparent ICP+intent scoring a rep can argue with, compliance gates that outrank revenue signals, human-in-the-loop by construction, and evals that run in CI with zero dependencies — the same pattern I'd ship behind a real CRM, with the JSON input swapped for CRM/licensed-enrichment connectors and the suppression list synced from the system of record.

---

Part of [100 Agentic AI Projects](../../README.md) — Agent #81 of 100.
