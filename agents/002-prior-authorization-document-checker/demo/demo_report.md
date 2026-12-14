# Prior-authorization document check report

**As of:** 2026-12-14 · **Crew:** Intake & Completeness Checker → Code & Documentation Matcher → Payer-Requirements Auditor → Packet Coordinator
**LLM explainer:** not requested

## Batch summary

| | Count |
|---|---|
| Packets | 11 |
| ✅ READY (human still reviews) | 3 |
| 🛠️ NEEDS_FIXES | 5 |
| 🚨 ESCALATE_TO_HUMAN | 3 |

Findings by rule: PA001×1, PA002×1, PA003×1, PA004×1, PA005×1, PA006×1, PA007×1, PA008×1, PA009×1, PA010×1, PA011×1, PA012×1, PA013×1, PA014×1, PA015×1, PA016×1

> Document/workflow check only — not medical advice, not a coverage or approval decision. This agent submits nothing to any payer; a human reviews every packet before submission.

## Decisions

| Packet | Patient (pseudonym) | Payer | Procedure | Deadline | Decision | Rules |
|---|---|---|---|---|---|---|
| PA-001 | PT-SYN-001 | PAYER-NORTHSTAR | 72148 | 2026-12-28 | ✅ READY | — |
| PA-002 | PT-SYN-002 | PAYER-NORTHSTAR | 72148 | 2026-12-28 | 🛠️ NEEDS_FIXES | PA001 |
| PA-003 | PT-SYN-003 | PAYER-NORTHSTAR | 72148 | 2026-12-28 | 🛠️ NEEDS_FIXES | PA002, PA006 |
| PA-004 | PT-SYN-004 | PAYER-NORTHSTAR | 72148 | 2026-12-28 | 🚨 ESCALATE_TO_HUMAN | PA007 |
| PA-005 | PT-SYN-005 | PAYER-NORTHSTAR | 72148 | 2026-12-28 | 🛠️ NEEDS_FIXES | PA005, PA008 |
| PA-006 | PT-SYN-006 | PAYER-NORTHSTAR | 72148 | 2026-12-10 | 🚨 ESCALATE_TO_HUMAN | PA003, PA010 |
| PA-007 | PT-SYN-007 | PAYER-HARBOR | 97110 | 2026-12-28 | ✅ READY | — |
| PA-008 | PT-SYN-008 | PAYER-NORTHSTAR | 72148 | 2026-12-16 | ✅ READY | PA009, PA011 |
| PA-009 | PT-SYN-009 | PAYER-NORTHSTAR | 70553 | 2026-12-28 | 🚨 ESCALATE_TO_HUMAN | PA012, PA014 |
| PA-010 | PT-SYN-010 | PAYER-NORTHSTAR | MRI-LUMBAR | 2026-12-28 | 🛠️ NEEDS_FIXES | PA004, PA013 |
| PA-011 | PT-SYN-011 | PAYER-NORTHSTAR | 72148 | 2026-12-28 | 🛠️ NEEDS_FIXES | PA015, PA016 |

### 🛠️ PA-002 — NEEDS_FIXES

- **PA001 [major] Required document missing** (Intake & Completeness Checker) — The payer checklist requires documents that are not in the packet; submitting now invites an administrative denial.
  - evidence: `missing: imaging_report` · expected: `all required document types present`

**Fix checklist:**
- [ ] Obtain and attach: imaging_report.

### 🛠️ PA-003 — NEEDS_FIXES

- **PA002 [major] Required document is stale** (Payer-Requirements Auditor) — The most recent copy of a required document is older than the payer's freshness window.
  - evidence: `clinical_notes: newest 2026-08-01 (135d old, max 90d)` · expected: `required documents within payer max-age window`
- **PA006 [major] Required signature missing** (Payer-Requirements Auditor) — A document type the payer requires to be signed has no signed copy in the packet.
  - evidence: `unsigned: pa_request_form` · expected: `signed copy of each signature-required document`

**Fix checklist:**
- [ ] Obtain a current version of the stale document(s).
- [ ] Route for signature: pa_request_form.

### 🚨 PA-004 — ESCALATE_TO_HUMAN

- **PA007 [critical] Patient ID mismatch across documents** (Code & Documentation Matcher) — A document in the packet belongs to a different patient ID than the packet — wrong-patient submission and privacy risk. Stop and verify by hand.
  - evidence: `PA-004-DOC-3 (imaging_report) patient PT-SYN-999 != packet PT-SYN-004` · expected: `every document patient_id = PT-SYN-004`

**Fix checklist:**
- [ ] Quarantine the packet; a human must verify each document belongs to this patient before anything is submitted.

### 🛠️ PA-005 — NEEDS_FIXES

- **PA005 [major] Diagnosis code missing or malformed** (Code & Documentation Matcher) — Diagnosis codes are absent or not ICD-10-shaped; most payers reject the packet outright. (Format check only — this agent never judges whether a diagnosis is correct.)
  - evidence: `malformed: M5450` · expected: `at least one ICD-10-shaped code, e.g. M54.50`
- **PA008 [major] Clinical-justification element missing** (Payer-Requirements Auditor) — The payer checklist requires justification elements that are not documented in the packet. (Presence check only — whether the justification is clinically sufficient is for the treating provider and payer reviewer, not this agent.)
  - evidence: `missing elements: failed_conservative_therapy, functional_limitation` · expected: `all checklist justification elements documented`

**Fix checklist:**
- [ ] Have coding confirm and enter valid ICD-10 diagnosis code(s).
- [ ] Ask the provider to document: failed_conservative_therapy, functional_limitation.

### 🚨 PA-006 — ESCALATE_TO_HUMAN

- **PA003 [major] Expired document in packet** (Payer-Requirements Auditor) — A document's expiry date has passed (e.g. consent or eligibility verification).
  - evidence: `PA-006-DOC-4 (eligibility_verification) expired 2026-12-01` · expected: `expiry on or after 2026-12-14`
- **PA010 [critical] Submission deadline passed** (Packet Coordinator) — The payer submission deadline has passed; a human must decide on late-submission / appeal options — do not just submit and hope.
  - evidence: `deadline 2026-12-10 < as_of 2026-12-14` · expected: `submission on or before 2026-12-10`

**Fix checklist:**
- [ ] Renew/replace the expired document(s).
- [ ] Escalate to the PA team lead for late-submission options.

### ✅ PA-008 — READY

- **PA009 [warning] Duplicate document in packet** (Intake & Completeness Checker) — The same document appears more than once; duplicates slow payer review and can mask a missing distinct document.
  - evidence: `PA-008-DOC-5 duplicates PA-008-DOC-2 (clinical_notes)` · expected: `each document included once`
- **PA011 [warning] Submission deadline urgent** (Packet Coordinator) — Deadline is within 3 days; prioritize this packet so fixes don't push it past the deadline.
  - evidence: `deadline 2026-12-16, as_of 2026-12-14` · expected: `submission comfortably before the deadline`

**Fix checklist:**
- [ ] Remove the duplicate copy/copies before submission.
- [ ] Expedite: complete fixes and human review today.

### 🚨 PA-009 — ESCALATE_TO_HUMAN

- **PA012 [critical] Procedure not on payer checklist covered codes** (Code & Documentation Matcher) — The procedure code is not in the checklist's covered-code list. This is not a coverage determination — the checklist may be stale or the code may need a different pathway — so a human must verify before submission.
  - evidence: `procedure 70553 not in ['72148', '73721', '97110', 'J7321']` · expected: `procedure code present in payer checklist, or a documented exception pathway`
- **PA014 [critical] Direct identifier in note excerpt** (Packet Coordinator) — The note excerpt contains a direct-identifier pattern (redacted here). This system works on pseudonyms only — remove identifiers before the packet moves anywhere.
  - evidence: `found: SSN-like number (values redacted)` · expected: `pseudonymized notes, no direct identifiers`

**Fix checklist:**
- [ ] Verify current payer policy / correct code with coding and the payer; do not submit until resolved.
- [ ] Redact the identifier(s), re-extract the excerpt, and follow your PHI-incident procedure if this left the secure environment.

### 🛠️ PA-010 — NEEDS_FIXES

- **PA004 [major] Procedure code missing or malformed** (Code & Documentation Matcher) — No valid CPT/HCPCS-shaped procedure code on the packet; the payer cannot process a request without one. (Format check only — code selection is a human/coder decision.)
  - evidence: `procedure_code: MRI-LUMBAR` · expected: `CPT (5 digits / 4 digits+T) or HCPCS (letter+4 digits)`
- **PA013 [major] Provider NPI missing or malformed** (Payer-Requirements Auditor) — The ordering/rendering provider NPI is absent or not 10 digits; payers reject packets without a valid NPI.
  - evidence: `npi: 12345` · expected: `10-digit NPI`

**Fix checklist:**
- [ ] Have coding confirm and enter the procedure code.
- [ ] Confirm the provider's NPI from credentialing records and enter it.

### 🛠️ PA-011 — NEEDS_FIXES

- **PA015 [major] Future-dated document** (Intake & Completeness Checker) — A document is dated after the check date — a data-entry error or a document that does not exist yet.
  - evidence: `PA-011-DOC-1 (pa_request_form) dated 2026-12-20` · expected: `document dates on or before 2026-12-14`
- **PA016 [major] Member ID missing** (Payer-Requirements Auditor) — No member/subscriber ID on the packet; the payer cannot match the request to a member.
  - evidence: `member_id: (empty)` · expected: `member ID present (pseudonymized in this system)`

**Fix checklist:**
- [ ] Correct the document date or replace with the actual signed document.
- [ ] Add the member ID from the eligibility record.

## Audit trail

**PA-001** (READY): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-002** (NEEDS_FIXES): PA001 ✗ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-003** (NEEDS_FIXES): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✗ · PA003 ✓ · PA006 ✗ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-004** (ESCALATE_TO_HUMAN): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✗ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-005** (NEEDS_FIXES): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✗ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✗ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-006** (ESCALATE_TO_HUMAN): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✗ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✗ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-007** (READY): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-008** (READY): PA001 ✓ · PA009 ✗ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✗ · PA014 ✓ · DECISION ✓
**PA-009** (ESCALATE_TO_HUMAN): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✗ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✗ · DECISION ✓
**PA-010** (NEEDS_FIXES): PA001 ✓ · PA009 ✓ · PA015 ✓ · PA004 ✗ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✗ · PA016 ✓ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
**PA-011** (NEEDS_FIXES): PA001 ✓ · PA009 ✓ · PA015 ✗ · PA004 ✓ · PA005 ✓ · PA007 ✓ · PA012 ✓ · PA002 ✓ · PA003 ✓ · PA006 ✓ · PA008 ✓ · PA013 ✓ · PA016 ✗ · PA010 ✓ · PA011 ✓ · PA014 ✓ · DECISION ✓
