# Agent #11 — Invoice-to-Payment Reconciliation Agent

**Industry:** Finance & Insurance · **Framework:** LangGraph · **Model:** open-source first (`llama3.1:8b` via Ollama, optional)

An accounts-payable agent that reconciles a batch of invoices against purchase orders, goods receipts, and prior payments — the classic **3-way match** — and recommends **PAY / HOLD / ESCALATE** per invoice with a full audit trail. Deterministic rules make every decision (no API key, no model, CI-safe); an optional local open-source LLM only explains the exceptions in plain language afterwards.

## Problem

AP teams lose money two ways: paying invoices that don't match what was ordered/received (over-billing, price creep, tax errors), and paying the *same* invoice twice — or paying a fraudster who redirected the vendor's bank details. LLM-only invoice checking is non-deterministic and can't be audited; a spreadsheet can't catch a duplicate submitted with different formatting (`INV-A-9001` vs `INV A 9001`). This agent splits the difference: **deterministic Decimal-exact rules for everything that touches money**, specialist graph nodes per concern, and an **optional LLM explainer** that can never change a decision.

**Non-goals:** executing payments (there is deliberately **no payment tool** — recommendation only, a human approves), OCR/PDF invoice extraction (input is structured JSON; extraction is an upstream agent's job), FX conversion, tax advice.

## Architecture

```mermaid
flowchart LR
    A[extract_normalize<br/>typed entities · Decimal] --> B[match<br/>REC001–005, 011, 013, 014<br/>duplicate · paid · PO · bank]
    B --> C[variance<br/>REC006–010, 012<br/>qty · price · tax · arithmetic]
    C --> D[decision<br/>PAY / HOLD / ESCALATE]
    D --> E{--ollama?}
    E -- yes --> F[llm_explain<br/>llama3.1:8b local<br/>text only, post-decision]
    E -- no --> G[coordinator<br/>batch summary · $ at risk]
    F --> G
    G --> H[markdown report]
    G --> I[JSON report + audit trail]
    G --> J[exit code]
```

Every node is a plain `state -> state` function over a shared `ReconState`. That gives two interchangeable runners:

| Runner | Command | Dependencies |
|---|---|---|
| Dependency-free graph runner (default, CI/mock mode) | `python -m invoice_recon.cli samples/ap_batch.json` | **none — stdlib only** |
| Real LangGraph `StateGraph` | `python -m invoice_recon.cli samples/ap_batch.json --langgraph` | `pip install langgraph` |

Honest note: the core is intentionally dependency-free so tests run anywhere with no installs and no keys; `src/invoice_recon/langgraph_adapter.py` wires the *identical* node functions into a real LangGraph `StateGraph` (verified — same 2 PAY / 8 HOLD / 5 ESCALATE on the demo batch). This is the production pattern: framework at the orchestration layer, portable logic in the nodes.

## Rules

| ID | Check | Decision impact |
|---|---|---|
| REC001 | Duplicate invoice (same vendor + normalized invoice number in batch) | 🚨 ESCALATE |
| REC002 | Already paid in full / partially paid | 🚨 / ⏸️ |
| REC003 | Remittance bank ≠ vendor master (or unknown vendor) | 🚨 ESCALATE |
| REC004 | Missing / unknown PO — no 3-way match possible | ⏸️ HOLD |
| REC005 | Invoice vendor ≠ PO vendor | 🚨 ESCALATE |
| REC006 | Qty billed > qty received | ⏸️ HOLD |
| REC007 | Qty billed > qty ordered | ⏸️ HOLD |
| REC008 | Unit price vs PO price (>1% variance) | ⏸️ HOLD |
| REC009 | Tax vs PO tax rate (>2¢ variance) | ⏸️ HOLD |
| REC010 | Invoice arithmetic: subtotal + tax ≠ total | ⏸️ HOLD |
| REC011 | No goods receipt for the PO | ⏸️ HOLD |
| REC012 | Billed SKU not on the PO | ⏸️ HOLD |
| REC013 | Invoice currency ≠ PO currency | ⏸️ HOLD |
| REC014 | Vendor bank details changed within 30 days before invoice | 🚨 ESCALATE |

Money math is `decimal.Decimal` end-to-end (parsed via `str`, `ROUND_HALF_UP` to cents) — never float. Each invoice also gets an **expected total** (PO price × min(billed, received, ordered) qty + expected tax) so a human sees what *should* be paid, not just that something is off.

## Quickstart

Mock mode (no key, no model, no installs — Python 3.10+):

```bash
cd agents/011-invoice-to-payment-reconciliation-agent
PYTHONPATH=src python3 -m invoice_recon.cli samples/ap_batch.json
PYTHONPATH=src python3 -m invoice_recon.cli samples/ap_batch.json --format json -o report.json
```

Exit code is `1` when any invoice ESCALATEs (add `--strict` to also fail on HOLD) — usable as a pre-payment gate in CI/cron.

With LangGraph:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m invoice_recon.cli samples/ap_batch.json --langgraph
```

With a local open-source model (optional plain-language explanations):

```bash
ollama pull llama3.1:8b
PYTHONPATH=src python3 -m invoice_recon.cli samples/ap_batch.json --ollama
```

Tests + evals:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests   # 22 tests
```

## Demo

`samples/ap_batch.json` is a fully synthetic AP batch (fictional vendors, fake bank last-4s): 15 invoices with seeded exceptions covering **all 14 rules**. Committed output in [`demo/`](demo/) was generated by actually running the CLI:

| | Count | Amount |
|---|---|---|
| Invoices | 15 | 21,722.77 |
| ✅ PAY (recommend) | 2 | 4,330.00 |
| ⏸️ HOLD | 8 | 6,529.52 |
| 🚨 ESCALATE | 5 | 10,863.25 |

Excerpt from [`demo/demo_report.md`](demo/demo_report.md):

> **REC003 [critical] Bank details differ from vendor master** — Remittance bank account on the invoice does not match the account on file — classic invoice-redirection fraud signal. Verify out-of-band before any payment.
> - expected: `account ending 7780` · actual: `account ending 9999`
>
> **REC001 [critical] Duplicate invoice** — Same vendor + invoice number as INV-001 already in this batch; paying both would be a duplicate payment.

Every invoice carries an audit trail of every check, pass or fail, e.g. `INV-001 (PAY): REC001 ✓ · REC002 ✓ · REC004 ✓ · … · DECISION ✓`.

## Evals

20 cases in [`evals/eval_cases.json`](evals/eval_cases.json) — each is a runnable mini-dataset with expected decision + rule IDs, executed by the test suite:

| Case | Expected |
|---|---|
| clean-3way-match | PAY |
| duplicate-invoice (formatting variant) | ESCALATE · REC001 |
| already-paid / partially-paid | ESCALATE / HOLD · REC002 |
| bank-mismatch / recent-bank-change / unknown-vendor | ESCALATE · REC003 / REC014 |
| missing-po | HOLD · REC004 |
| vendor-mismatch | ESCALATE · REC005 |
| billed-more-than-received / -than-ordered | HOLD · REC006 / REC007 |
| price-variance / price-within-tolerance (0.5%) | HOLD · REC008 / PAY |
| tax-variance / tax-rounding-tolerance (2¢) | HOLD · REC009 / PAY |
| arithmetic-mismatch | HOLD · REC010 |
| no-receipt | HOLD · REC011 + REC006 |
| unknown-sku / currency-mismatch | HOLD · REC012 / REC013 |
| escalate-beats-hold (fraud + variance) | ESCALATE · REC003 + REC008 |

## Guardrails & failure modes

- **No payment execution.** The agent only recommends; there is no tool that moves money, and a test asserts no such surface exists. A human approves every payment.
- **Duplicate-payment prevention** is layered: in-batch duplicate fingerprints (formatting-insensitive), prior-payment matching, partial-payment holds.
- **LLM cannot decide.** The Ollama explainer runs *after* the decision node, returns text only, and bank details are never sent to the model. If Ollama is absent it skips gracefully and decisions are unchanged (tested).
- **Auditability:** every check logs pass/fail with rule ID, expected vs actual — the JSON report is the audit record.
- **Known limits:** duplicate detection is within-batch + recorded payments (a duplicate paid last quarter under a *different* invoice number won't match); quantities aggregate across receipts but partial-invoice-against-one-PO cumulative billing isn't tracked across batches; tax is a single PO rate (no jurisdiction logic); bank check compares last-4 only, as real systems should never store full account numbers in an agent. Malformed input fails loudly (`ValueError`) rather than silently paying.

## What this demonstrates

Production agent design for finance: graph-structured specialist nodes, deterministic-core/LLM-shell separation, Decimal money handling, fraud-signal escalation, human-in-the-loop by construction, and evals that run in CI with zero dependencies — the same pattern I'd ship behind a real AP workflow, with the JSON input swapped for ERP connectors.

---

Part of [100 Agentic AI Projects](../../README.md) — Agent #11 of 100.
