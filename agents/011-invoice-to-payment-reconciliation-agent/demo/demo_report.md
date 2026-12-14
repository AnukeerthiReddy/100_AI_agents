# Invoice reconciliation report

**Pipeline:** extract_normalize → match → variance → decision → coordinator
**LLM explainer:** not requested (mock mode)

## Batch summary

| | Count | Amount |
|---|---|---|
| Invoices | 15 | 21722.77 |
| ✅ PAY (recommend) | 2 | 4330.00 |
| ⏸️ HOLD | 8 | 6529.52 |
| 🚨 ESCALATE | 5 | 10863.25 |

Exceptions by rule: REC001×1, REC002×1, REC003×1, REC004×1, REC005×1, REC006×2, REC007×1, REC008×1, REC009×1, REC010×1, REC011×1, REC012×1, REC013×1, REC014×1

> Recommendation only — this agent has no payment-execution tool. A human approves every payment.

## Decisions

| Invoice | Vendor | PO | Total | Expected | Decision | Rules |
|---|---|---|---|---|---|---|
| INV-001 (INV-A-9001) | V-ACME | PO-1001 | USD 2165.00 | 2165.00 | ✅ PAY | — |
| INV-002 (INV A 9001) | V-ACME | PO-1001 | USD 2165.00 | 2165.00 | 🚨 ESCALATE | REC001 |
| INV-003 (INV-N-501) | V-NORTH | PO-1002 | USD 1590.00 | 1590.00 | 🚨 ESCALATE | REC002 |
| INV-004 (INV-D-77) | V-DELTA | PO-1003 | USD 5000.00 | 5000.00 | 🚨 ESCALATE | REC003 |
| INV-005 (INV-O-310) | V-ORBIT | — | USD 433.00 | — | ⏸️ HOLD | REC004 |
| INV-006 (INV-A-9002) | V-ACME | PO-1001 | USD 1299.00 | 1082.50 | ⏸️ HOLD | REC006, REC007 |
| INV-007 (INV-N-502) | V-NORTH | PO-1002 | USD 593.60 | 530.00 | ⏸️ HOLD | REC008 |
| INV-008 (INV-A-9003) | V-ACME | PO-1001 | USD 240.00 | 216.50 | ⏸️ HOLD | REC009 |
| INV-009 (INV-N-503) | V-NORTH | PO-1002 | USD 300.00 | 265.00 | ⏸️ HOLD | REC010 |
| INV-010 (INV-O-311) | V-ORBIT | PO-1001 | USD 108.25 | 108.25 | 🚨 ESCALATE | REC005 |
| INV-011 (INV-A-9004) | V-ACME | PO-1005 | USD 1082.50 | 0.00 | ⏸️ HOLD | REC011, REC006 |
| INV-012 (INV-D-78) | V-DELTA | PO-1003 | USD 2000.00 | 2000.00 | 🚨 ESCALATE | REC014 |
| INV-013 (INV-O-312) | V-ORBIT | PO-1004 | USD 2165.00 | 2165.00 | ✅ PAY | — |
| INV-014 (INV-N-504) | V-NORTH | PO-1006 | USD 1500.00 | 1500.00 | ⏸️ HOLD | REC013 |
| INV-015 (INV-A-9005) | V-ACME | PO-1001 | USD 1081.42 | 0.00 | ⏸️ HOLD | REC012 |

### 🚨 INV-002 — ESCALATE

- **REC001 [critical] Duplicate invoice** — Same vendor + invoice number as INV-001 already in this batch; paying both would be a duplicate payment.
  - expected: `one invoice per vendor + invoice number` · actual: `V-ACME / INV A 9001 (again)`

### 🚨 INV-003 — ESCALATE

- **REC002 [critical] Already paid** — Payment PAY-77 of 1590.00 already settled this invoice; a second payment would duplicate it.
  - expected: `no prior payment` · actual: `paid 1590.00`

### 🚨 INV-004 — ESCALATE

- **REC003 [critical] Bank details differ from vendor master** — Remittance bank account on the invoice does not match the account on file — classic invoice-redirection fraud signal. Verify out-of-band before any payment.
  - expected: `account ending 7780` · actual: `account ending 9999`

### ⏸️ INV-005 — HOLD

- **REC004 [high] Missing purchase order** — Invoice references no PO in the system; 3-way match cannot be performed.
  - expected: `valid po_id` · actual: `(none)`

### ⏸️ INV-006 — HOLD

- **REC006 [high] Billed more than received** — WIDGET-A: billed qty 120 but only 100 received per goods receipts.
  - expected: `<= 100` · actual: `120`
- **REC007 [high] Billed more than ordered** — WIDGET-A: billed qty 120 exceeds PO qty 100.
  - expected: `<= 100` · actual: `120`

### ⏸️ INV-007 — HOLD

- **REC008 [high] Unit-price variance** — PAPER: billed 5.60 vs PO price 5.00 (12.0% variance, tolerance 1.00%).
  - expected: `5.00` · actual: `5.60`

### ⏸️ INV-008 — HOLD

- **REC009 [high] Tax variance** — Tax billed 40.00; expected 16.50 (8.25% of subtotal 200.00).
  - expected: `16.50` · actual: `40.00`

### ⏸️ INV-009 — HOLD

- **REC010 [high] Invoice arithmetic mismatch** — Lines sum to 250.00 + tax 15.00 = 265.00, but the invoice total says 300.00.
  - expected: `265.00` · actual: `300.00`

### 🚨 INV-010 — ESCALATE

- **REC005 [critical] Vendor mismatch** — Invoice is from V-ORBIT but PO-1001 was issued to V-ACME.
  - expected: `V-ACME` · actual: `V-ORBIT`

### ⏸️ INV-011 — HOLD

- **REC011 [high] No goods receipt** — No receipt recorded against PO-1005; cannot confirm the goods/services were delivered.
  - expected: `>= 1 receipt` · actual: `0 receipts`
- **REC006 [high] Billed more than received** — GADGET: billed qty 10 but only 0 received per goods receipts.
  - expected: `<= 0` · actual: `10`

### 🚨 INV-012 — ESCALATE

- **REC014 [critical] Vendor bank details changed recently** — Vendor master bank account changed on 2026-11-20, 15 day(s) before this invoice. Confirm the change with a known contact, not the invoice.
  - expected: `no change within 30 days` · actual: `changed 2026-11-20`

### ⏸️ INV-014 — HOLD

- **REC013 [high] Currency mismatch** — Invoice is in USD, PO is in EUR; amounts are not comparable without an FX rate.
  - expected: `EUR` · actual: `USD`

### ⏸️ INV-015 — HOLD

- **REC012 [high] Line not on purchase order** — SKU MYSTERY-ITEM was billed but never ordered on PO-1001.
  - expected: `SKU on PO` · actual: `MYSTERY-ITEM`

## Audit trail

**INV-001** (PAY): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✓
**INV-002** (ESCALATE): REC001 ✗ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-003** (ESCALATE): REC001 ✓ · REC002 ✗ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-004** (ESCALATE): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✗ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-005** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✗ · REC003 ✓ · REC014 ✓ · REC010 ✓ · DECISION ✗
**INV-006** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✗ · REC007 ✗ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-007** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✗ · REC009 ✓ · DECISION ✗
**INV-008** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✗ · DECISION ✗
**INV-009** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✗ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-010** (ESCALATE): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✗ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-011** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✗ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✗ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-012** (ESCALATE): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✗ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-013** (PAY): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✓
**INV-014** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✗ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✓ · REC006 ✓ · REC007 ✓ · REC008 ✓ · REC009 ✓ · DECISION ✗
**INV-015** (HOLD): REC001 ✓ · REC002 ✓ · REC004 ✓ · REC005 ✓ · REC013 ✓ · REC011 ✓ · REC003 ✓ · REC014 ✓ · REC010 ✓ · REC012 ✗ · REC009 ✓ · DECISION ✗
