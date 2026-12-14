# Agent #2 — Prior-Authorization Document Checker

**Industry:** Healthcare · **Framework:** CrewAI · **Model:** open-source first (`qwen2.5:7b` via Ollama, optional)

A specialist-crew agent that checks whether a prior-authorization (PA) document packet is **complete and internally consistent** against the payer's requirements checklist, and returns **READY / NEEDS_FIXES / ESCALATE_TO_HUMAN** per packet with rule IDs, evidence, a fix checklist, and a full audit trail. Deterministic rules make every decision (no API key, no model, CI-safe); an optional local open-source LLM only explains the findings in plain language afterwards.

## Problem

Prior authorizations get denied administratively all the time — not because the care was wrong, but because a required document was missing, stale, or unsigned, a code was malformed, or the justification element the payer asked for wasn't documented. Worse, a packet can contain **another patient's document**, or identifiers that should never leave the secure environment. LLM-only checking is non-deterministic and unauditable for this; a human eyeballing every packet doesn't scale. This agent splits the difference: a **CrewAI-style crew of four specialist roles**, each owning deterministic checks, plus an **optional LLM narrator** that can never change a decision.

**Non-goals:** medical advice or diagnosis, coverage/approval determinations (PA012 flags "not on the checklist" for a human — it never decides coverage), choosing or correcting clinical codes, OCR/PDF extraction (input is structured JSON; extraction is an upstream agent's job), and submitting anything to a payer — there is deliberately **no submission tool**. A human reviews every packet before submission, including READY ones.

## Architecture

```mermaid
flowchart LR
    A[Intake & Completeness Checker<br/>PA001 missing · PA009 duplicate<br/>PA015 future-dated] --> B[Code & Documentation Matcher<br/>PA004 procedure · PA005 diagnosis<br/>PA007 patient mismatch · PA012 checklist]
    B --> C[Payer-Requirements Auditor<br/>PA002 stale · PA003 expired · PA006 unsigned<br/>PA008 justification · PA013 NPI · PA016 payer/member]
    C --> D[Packet Coordinator<br/>PA010/PA011 deadline · PA014 identifiers<br/>READY / NEEDS_FIXES / ESCALATE]
    D --> E{--ollama / --crewai?}
    E -- yes --> F[LLM narrator<br/>qwen2.5:7b local<br/>text only, post-decision]
    E -- no --> G[fix checklist + audit trail]
    F --> G
    G --> H[markdown report]
    G --> I[JSON report]
    G --> J[exit code]
```

Each role is a plain `state -> state` function over a shared `CrewState`. That gives two interchangeable runners:

| Runner | Command | Dependencies |
|---|---|---|
| Dependency-free crew runner (default, CI/mock mode) | `python -m pa_doc_checker.cli samples/pa_packets.json` | **none — stdlib only** |
| Real CrewAI `Crew` narration | `python -m pa_doc_checker.cli samples/pa_packets.json --crewai` | `pip install crewai` + local Ollama |

Honest note: the core is intentionally dependency-free so tests run anywhere with no installs and no keys. `src/pa_doc_checker/crewai_adapter.py` wires the same four roles into a real CrewAI `Crew` (one `Agent` + `Task` per role, sequential `Process`, `LLM(model="ollama/qwen2.5:7b")`) that narrates the deterministic findings — but **CrewAI was not installed in the build environment, so the adapter was written against the documented API and not executed there**; the deterministic path is the tested one (31 tests), and `--crewai` without the package exits `2` with an install hint (verified). This is the production pattern for healthcare document workflows: framework for orchestration/narration, deterministic rules for anything that gates a submission.

## Rules

Severity drives the decision: any **critical** → ESCALATE_TO_HUMAN, any **major** → NEEDS_FIXES, **warnings** alone → still READY (noted in the fix checklist).

| ID | Role | Check | Severity |
|---|---|---|---|
| PA001 | Intake | Required document type missing from packet | major |
| PA002 | Auditor | Newest copy of a required document older than payer max-age | major |
| PA003 | Auditor | Document expiry date passed (e.g. eligibility, consent) | major |
| PA004 | Matcher | Procedure code missing / not CPT- or HCPCS-shaped | major |
| PA005 | Matcher | Diagnosis codes missing / not ICD-10-shaped | major |
| PA006 | Auditor | Signature-required document has no signed copy | major |
| PA007 | Matcher | Patient ID on a document ≠ packet patient ID (wrong-patient risk) | 🚨 critical |
| PA008 | Auditor | Payer-required clinical-justification element not documented | major |
| PA009 | Intake | Duplicate document (same content hash, or type+date+patient) | warning |
| PA010 | Coordinator | Submission deadline already passed | 🚨 critical |
| PA011 | Coordinator | Submission deadline within 3 days | warning |
| PA012 | Matcher | Procedure code not in payer checklist covered-code list | 🚨 critical |
| PA013 | Auditor | Provider NPI missing / not 10 digits | major |
| PA014 | Coordinator | Direct-identifier pattern (SSN/email/phone) in note excerpt | 🚨 critical |
| PA015 | Intake | Document dated in the future | major |
| PA016 | Auditor | No checklist for payer / checklist payer mismatch / member ID missing | 🚨 / major |

Code checks are **format-only** (CPT/HCPCS/ICD-10/NPI shape) — whether a code is clinically correct is a coder/provider decision. Justification checks are **presence-only** — sufficiency is for the treating provider and payer reviewer. An unknown payer escalates (PA016): the agent never guesses a payer's requirements.

## Quickstart

Mock mode (no key, no model, no installs — Python 3.10+):

```bash
cd agents/002-prior-authorization-document-checker
PYTHONPATH=src python3 -m pa_doc_checker.cli samples/pa_packets.json
PYTHONPATH=src python3 -m pa_doc_checker.cli samples/pa_packets.json --format json -o report.json
```

Exit code is `1` when any packet ESCALATEs (add `--strict` to also fail on NEEDS_FIXES) — usable as a pre-submission gate in CI/cron. `--crewai` without CrewAI installed exits `2`.

With CrewAI (narration by a real crew; decisions stay deterministic):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
ollama pull qwen2.5:7b
PYTHONPATH=src .venv/bin/python -m pa_doc_checker.cli samples/pa_packets.json --crewai
```

With a local open-source model (optional plain-language explanations):

```bash
ollama pull qwen2.5:7b
PYTHONPATH=src python3 -m pa_doc_checker.cli samples/pa_packets.json --ollama
```

Tests + evals:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests   # 31 tests
```

## Demo

`samples/pa_packets.json` is a fully synthetic batch (fictional payers/providers, patient pseudonyms only, no PHI): 11 packets with seeded findings covering **all 16 rules, each exactly once**. Committed output in [`demo/`](demo/) was generated by actually running the CLI (exit code `1`):

| | Count |
|---|---|
| Packets | 11 |
| ✅ READY (human still reviews) | 3 |
| 🛠️ NEEDS_FIXES | 5 |
| 🚨 ESCALATE_TO_HUMAN | 3 |

Excerpt from [`demo/demo_report.md`](demo/demo_report.md):

> **PA007 [critical] Patient ID mismatch across documents** — A document in the packet belongs to a different patient ID than the packet — wrong-patient submission and privacy risk. Stop and verify by hand.
> - evidence: `PA-004-DOC-3 (imaging_report) patient PT-SYN-999 != packet PT-SYN-004`
>
> **PA014 [critical] Direct identifier in note excerpt** — … (values redacted) … This system works on pseudonyms only.

Note PA-008 is READY with two warnings (duplicate document + urgent deadline) — warnings surface in the fix checklist without blocking. Every packet carries an audit trail of all 16 checks, pass or fail, e.g. `PA-001 (READY): PA001 ✓ · PA009 ✓ · … · DECISION ✓`.

## Evals

20 cases in [`evals/eval_cases.json`](evals/eval_cases.json) — each is a runnable mini-dataset with expected decision + rule IDs (and rules that must *not* fire), executed by the test suite; together they cover all 16 rules:

| Case | Expected |
|---|---|
| clean-packet / hcpcs-procedure-code (J7321) | READY |
| missing-required-document | NEEDS_FIXES · PA001 |
| stale-document / expired-document | NEEDS_FIXES · PA002 / PA003 |
| invalid-procedure-code | NEEDS_FIXES · PA004 (not PA012) |
| missing-diagnosis / malformed-diagnosis | NEEDS_FIXES · PA005 |
| unsigned-required-document | NEEDS_FIXES · PA006 |
| patient-id-mismatch | ESCALATE · PA007 |
| missing-justification-elements | NEEDS_FIXES · PA008 |
| duplicate-document-warning | READY · PA009 |
| deadline-passed / deadline-urgent-warning | ESCALATE · PA010 / READY · PA011 |
| procedure-not-on-checklist | ESCALATE · PA012 (not PA004) |
| invalid-provider-npi | NEEDS_FIXES · PA013 |
| identifier-in-note | ESCALATE · PA014 |
| future-dated-document | NEEDS_FIXES · PA015 |
| unknown-payer-checklist | ESCALATE · PA016 |
| escalate-beats-needs-fixes (PA012 + PA001) | ESCALATE |

## Guardrails & failure modes

- **Not medical advice, not a coverage decision.** Format/presence checks only; PA012 explicitly routes to a human instead of determining coverage. READY means "documents complete", never "approved".
- **No payer submission.** There is no submission tool, and a test asserts no such surface exists. A human reviews and submits every packet.
- **PHI minimization by design.** Inputs use patient/member pseudonyms; PA014 scans note excerpts for direct-identifier patterns and **redacts values from evidence** (tested — the planted identifier never appears in either report). The LLM explainer/narrator receives only packet IDs, decisions, and rule titles — never note excerpts or patient/member IDs (tested). In production this belongs inside the HIPAA boundary with real checklists versioned per payer.
- **LLM cannot decide.** The Ollama/CrewAI narrator runs *after* the coordinator fixes decisions, returns text only, and skips gracefully if Ollama is absent (tested, and verified live: `--ollama` with no server reports `skipped` and decisions are unchanged).
- **Auditability:** every check logs pass/fail with rule ID, role, evidence vs expectation, and a concrete fix step — the JSON report is the audit record.
- **Known limits:** checklists are only as current as the payer policy they're transcribed from (stale checklist → false PA012/PA001; version and date them in production); code validation is shape-only (no CPT/ICD-10 validity or bundling edits); justification presence is taken from structured input, not read from note text; duplicate detection needs content hashes to be reliable (type+date+patient is a fallback); deadline logic is calendar-day based (no payer business-day/holiday rules). Malformed input fails loudly (`ValueError`) rather than silently passing a packet.

## What this demonstrates

Production agent design for healthcare operations: CrewAI-style specialist roles with clear ownership, deterministic-core/LLM-shell separation, wrong-patient and PHI-leak escalation, human-in-the-loop by construction, and evals that run in CI with zero dependencies — the same pattern I'd ship behind a real PA workflow, with the JSON input swapped for EHR/payer-portal connectors inside the HIPAA boundary.

---

Part of [100 Agentic AI Projects](../../README.md) — Agent #2 of 100.
