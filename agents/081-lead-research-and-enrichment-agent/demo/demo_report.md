# Lead Research & Enrichment Report

As of 2026-12-15 · 12 leads · deterministic ICP-fit + intent scoring · research/routing only — no outreach is sent by this agent.

| Decision | Count |
|---|---|
| ✅ QUALIFIED_FOR_HUMAN_REVIEW | 3 |
| 🌱 NURTURE | 1 |
| 🛠️ NEEDS_DATA | 6 |
| ⛔ DISQUALIFIED | 1 |
| 🚨 SUPPRESSED_DO_NOT_CONTACT | 1 |

## Ranked leads

| Lead | Company | Score | Decision | Rules |
|---|---|---|---|---|
| LEAD-001 | Northwind Analytics (fictional) | 96.0 | ✅ QUALIFIED_FOR_HUMAN_REVIEW | — |
| LEAD-002 | Bluefin Payments (fictional) | 89.0 | ✅ QUALIFIED_FOR_HUMAN_REVIEW | — |
| LEAD-009 | Pipelineworks (fictional) | 87.0 | ✅ QUALIFIED_FOR_HUMAN_REVIEW | LR008, LR009 |
| LEAD-011 | Quietstack (fictional) | 53.2 | 🌱 NURTURE | LR014, LR015 |
| LEAD-004 | Northwind Analytics (fictional) | 96.0 | 🛠️ NEEDS_DATA | LR001 |
| LEAD-006 | Dataforge Systems (fictional) | 96.0 | 🛠️ NEEDS_DATA | LR003 |
| LEAD-007 | Cloudhaven (fictional) | 96.0 | 🛠️ NEEDS_DATA | LR004 |
| LEAD-008 | Metricly (fictional) | 95.44 | 🛠️ NEEDS_DATA | LR005, LR007 |
| LEAD-005 | Brightpath Learning (fictional) | 58.33 | 🛠️ NEEDS_DATA | LR002, LR013, LR014, LR016 |
| LEAD-012 | Mystery Ventures (fictional) | 1.67 | 🛠️ NEEDS_DATA | LR013, LR014, LR015, LR016, LR017 |
| LEAD-010 | Heavyforge Manufacturing (fictional) | 4.44 | ⛔ DISQUALIFIED | LR010, LR011, LR012, LR013, LR014, LR015 |
| LEAD-003 | Carebridge Health (fictional) | 98.0 | 🚨 SUPPRESSED_DO_NOT_CONTACT | LR006 |

## LEAD-001 — Northwind Analytics (fictional) (northwind-analytics.example.com)

**Decision:** ✅ QUALIFIED_FOR_HUMAN_REVIEW · **Score:** 96.0/100 · **Title:** VP Engineering

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | enrichment.company_registry |
| size_band | 10/10 | 320 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-TX is a target region | enrichment.company_registry |
| tech_fit | 20/20 | matched tech keywords: kubernetes, postgres, aws | enrichment.tech_stack |
| title_relevance | 20/20 | title 'VP Engineering' matches target titles | lead.contact_title |
| intent | 16.0/20 | strongest recency-weighted intent = 0.80 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:** none.

**Research brief (draft — human approves any outreach):**

Why it fits:
- tech_fit: matched tech keywords: kubernetes, postgres, aws [source: enrichment.tech_stack]
- title_relevance: title 'VP Engineering' matches target titles [source: lead.contact_title]
- intent: strongest recency-weighted intent = 0.80 from 1 signal(s) [source: enrichment.intent_signals]
Intent signals:
- pricing_page_visit (strength 0.8, 2026-12-10) [source: enrichment.intent_signals]
Suggested human talking points:
- Reference their known stack (aws, kubernetes, postgres) and ask how it is scaling [source: enrichment.tech_stack.technologies]
- Open on the recent intent signal rather than a cold pitch [source: enrichment.intent_signals]
- Frame for a VP Engineering: team-level outcomes, not features [source: lead.contact_title]
_Draft research brief only — a human must review and approve any outreach. No message has been sent._

**Next step:** Human reviews the research brief and decides whether/how to reach out. Nothing is sent automatically.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-002 — Bluefin Payments (fictional) (bluefin-payments.example.com)

**Decision:** ✅ QUALIFIED_FOR_HUMAN_REVIEW · **Score:** 89.0/100 · **Title:** Head of Data

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | FinTech is a target industry | enrichment.company_registry |
| size_band | 10/10 | 850 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-CA is a target region | enrichment.company_registry |
| tech_fit | 16/20 | matched tech keywords: snowflake, kafka | enrichment.tech_stack |
| title_relevance | 20/20 | title 'Head of Data' matches target titles | lead.contact_title |
| intent | 13.0/20 | strongest recency-weighted intent = 0.65 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:** none.

**Research brief (draft — human approves any outreach):**

Why it fits:
- title_relevance: title 'Head of Data' matches target titles [source: lead.contact_title]
- tech_fit: matched tech keywords: snowflake, kafka [source: enrichment.tech_stack]
- industry: FinTech is a target industry [source: enrichment.company_registry]
Intent signals:
- demo_request (strength 0.65, 2026-12-05) [source: enrichment.intent_signals]
Suggested human talking points:
- Reference their known stack (kafka, snowflake) and ask how it is scaling [source: enrichment.tech_stack.technologies]
- Open on the recent intent signal rather than a cold pitch [source: enrichment.intent_signals]
- Frame for a Head of Data: team-level outcomes, not features [source: lead.contact_title]
_Draft research brief only — a human must review and approve any outreach. No message has been sent._

**Next step:** Human reviews the research brief and decides whether/how to reach out. Nothing is sent automatically.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-009 — Pipelineworks (fictional) (pipelineworks.example.com)

**Decision:** ✅ QUALIFIED_FOR_HUMAN_REVIEW · **Score:** 87.0/100 · **Title:** Director of Platform

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | FinTech is a target industry | enrichment.company_registry |
| size_band | 10/10 | 900 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-TX is a target region | enrichment.company_registry |
| tech_fit | 16/20 | matched tech keywords: kubernetes, postgres | enrichment.tech_stack |
| title_relevance | 20/20 | title 'Director of Platform' matches target titles | lead.contact_title |
| intent | 11.0/20 | strongest recency-weighted intent = 0.55 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR008 [warning] Stale enrichment data** — Newest enrichment is 132 days old (limit 90)
  - evidence: `enrichment_updated_at=2026-08-05`
  - next step: Refresh enrichment from an approved source before outreach.
- **LR009 [warning] Enrichment source conflict** — Enrichment sources disagree; higher-confidence value used and flagged for reconciliation
  - evidence: `industry: lead='SaaS' vs registry='FinTech'; employee_count: lead=300 vs registry=900`
  - next step: Reconcile the conflicting fields against the source of truth.

**Research brief (draft — human approves any outreach):**

Why it fits:
- title_relevance: title 'Director of Platform' matches target titles [source: lead.contact_title]
- tech_fit: matched tech keywords: kubernetes, postgres [source: enrichment.tech_stack]
- industry: FinTech is a target industry [source: enrichment.company_registry]
Intent signals:
- webinar_attendance (strength 0.55, 2026-12-01) [source: enrichment.intent_signals]
Suggested human talking points:
- Reference their known stack (kubernetes, postgres) and ask how it is scaling [source: enrichment.tech_stack.technologies]
- Open on the recent intent signal rather than a cold pitch [source: enrichment.intent_signals]
- Frame for a Director of Platform: team-level outcomes, not features [source: lead.contact_title]
_Draft research brief only — a human must review and approve any outreach. No message has been sent._

**Next step:** Human reviews the research brief and decides whether/how to reach out. Nothing is sent automatically.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✗ · LR009 ✗ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-011 — Quietstack (fictional) (quietstack.example.com)

**Decision:** 🌱 NURTURE · **Score:** 53.2/100 · **Title:** Engineering Manager

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | enrichment.company_registry |
| size_band | 10/10 | 180 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-WA is a target region | enrichment.company_registry |
| tech_fit | 10/20 | matched tech keywords: kubernetes | enrichment.tech_stack |
| title_relevance | 0/20 | title 'Engineering Manager' is not a target title | lead.contact_title |
| intent | 3.2/20 | strongest recency-weighted intent = 0.16 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR014 [warning] Weak or no intent signal** — Weak or no recent intent signal
  - evidence: `effective_intent=0.16`
  - next step: No recent intent — nurture until a signal appears.
- **LR015 [warning] Contact title not in target set** — Contact title not in target set
  - evidence: `contact_title=Engineering Manager`
  - next step: Find a contact in a target role, or confirm this contact owns the problem.

**Next step:** Keep in nurture; re-score when a new intent signal or enrichment arrives.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✗ · LR015 ✗ · LR016 ✓ · LR017 ✓

## LEAD-004 — Northwind Analytics (fictional) (northwind-analytics.example.com)

**Decision:** 🛠️ NEEDS_DATA · **Score:** 96.0/100 · **Title:** VP Engineering

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | enrichment.company_registry |
| size_band | 10/10 | 320 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-TX is a target region | enrichment.company_registry |
| tech_fit | 20/20 | matched tech keywords: kubernetes, postgres, aws | enrichment.tech_stack |
| title_relevance | 20/20 | title 'VP Engineering' matches target titles | lead.contact_title |
| intent | 16.0/20 | strongest recency-weighted intent = 0.80 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR001 [major] Duplicate lead** — Same email address as an earlier lead in the batch
  - evidence: `email matches LEAD-001`
  - next step: Merge into the canonical lead record; keep one owner.

**Next step:** Merge into the canonical lead record; keep one owner.

Audit trail: LR001 ✗ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-006 — Dataforge Systems (fictional) (dataforge.example.com)

**Decision:** 🛠️ NEEDS_DATA · **Score:** 96.0/100 · **Title:** VP Engineering

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | enrichment.company_registry |
| size_band | 10/10 | 320 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-TX is a target region | enrichment.company_registry |
| tech_fit | 20/20 | matched tech keywords: kubernetes, postgres, aws | enrichment.tech_stack |
| title_relevance | 20/20 | title 'VP Engineering' matches target titles | lead.contact_title |
| intent | 16.0/20 | strongest recency-weighted intent = 0.80 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR003 [major] Invalid email format** — Email address missing or malformed
  - evidence: `email does not match name@domain.tld shape`
  - next step: Correct the email address from a verified business source.

**Next step:** Correct the email address from a verified business source.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✗ · LR004 – · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-007 — Cloudhaven (fictional) (cloudhaven.example.com)

**Decision:** 🛠️ NEEDS_DATA · **Score:** 96.0/100 · **Title:** VP Engineering

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | enrichment.company_registry |
| size_band | 10/10 | 320 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-TX is a target region | enrichment.company_registry |
| tech_fit | 20/20 | matched tech keywords: kubernetes, postgres, aws | enrichment.tech_stack |
| title_relevance | 20/20 | title 'VP Engineering' matches target titles | lead.contact_title |
| intent | 16.0/20 | strongest recency-weighted intent = 0.80 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR004 [major] Email domain does not match company domain** — Email domain differs from company domain — contact may not work there
  - evidence: `somewhere-else.example.com != cloudhaven.example.com`
  - next step: Verify the contact actually works at this company.

**Next step:** Verify the contact actually works at this company.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✗ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-008 — Metricly (fictional) (metricly.example.com)

**Decision:** 🛠️ NEEDS_DATA · **Score:** 95.44/100 · **Title:** VP Engineering

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | enrichment.company_registry |
| size_band | 10/10 | 320 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-TX is a target region | enrichment.company_registry |
| tech_fit | 20/20 | matched tech keywords: kubernetes, postgres, aws | enrichment.tech_stack |
| title_relevance | 20/20 | title 'VP Engineering' matches target titles | lead.contact_title |
| intent | 16.0/20 | strongest recency-weighted intent = 0.80 from 1 signal(s) | enrichment.intent_signals |
| completeness | 4.44/5 | 89% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR005 [major] Personal email domain** — Contact uses a personal email domain — business contact details required
  - evidence: `email domain gmail.com is a personal provider`
  - next step: Obtain a business email address; do not use the personal one.
- **LR007 [critical] Missing consent / lawful-basis flag** — No consent / lawful-basis flag recorded — outreach basis is the operator's responsibility
  - evidence: `consent_basis is missing`
  - next step: Record a lawful basis (e.g. consent / legitimate-interest assessment) before any outreach.

**Next step:** Obtain a business email address; do not use the personal one.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 – · LR005 ✗ · LR006 ✓ · LR007 ✗ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓

## LEAD-005 — Brightpath Learning (fictional) (no domain)

**Decision:** 🛠️ NEEDS_DATA · **Score:** 58.33/100 · **Title:** VP Engineering

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | SaaS is a target industry | lead |
| size_band | 10/10 | 200 employees inside 50-2000 band | lead |
| region | 10/10 | US-TX is a target region | lead |
| tech_fit | 0/20 | matched tech keywords: none | — |
| title_relevance | 20/20 | title 'VP Engineering' matches target titles | lead.contact_title |
| intent | 0.0/20 | strongest recency-weighted intent = 0.00 from 0 signal(s) | — |
| completeness | 3.33/5 | 67% of key fields present; avg source confidence 0.60 | — |

**Findings:**

- **LR002 [major] Missing company domain** — No company domain to enrich or verify against
  - evidence: `company_domain is null`
  - next step: Find and verify the company's business domain, then re-run.
- **LR013 [warning] No tech-stack fit** — No ICP tech keyword in known stack
  - evidence: `technologies=[]`
  - next step: No known tech fit — confirm stack before prioritising.
- **LR014 [warning] Weak or no intent signal** — Weak or no recent intent signal
  - evidence: `effective_intent=0.00`
  - next step: No recent intent — nurture until a signal appears.
- **LR016 [major] Low data completeness / confidence** — Too little verified data to route confidently
  - evidence: `completeness=67%, avg_confidence=0.60, missing=company_domain, technologies, intent_signals`
  - next step: Enrich the missing fields from approved sources, then re-run.

**Next step:** Find and verify the company's business domain, then re-run.

Audit trail: LR001 ✓ · LR002 ✗ · LR003 ✓ · LR004 – · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 – · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✗ · LR014 ✗ · LR015 ✓ · LR016 ✗ · LR017 ✓

## LEAD-012 — Mystery Ventures (fictional) (mystery-ventures.example.com)

**Decision:** 🛠️ NEEDS_DATA · **Score:** 1.67/100 · **Title:** unknown

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 0/15 | industry unknown | — |
| size_band | 0/10 | employee count unknown | — |
| region | 0/10 | region unknown | — |
| tech_fit | 0/20 | matched tech keywords: none | — |
| title_relevance | 0/20 | contact title unknown | — |
| intent | 0.0/20 | strongest recency-weighted intent = 0.00 from 0 signal(s) | — |
| completeness | 1.67/5 | 33% of key fields present; avg source confidence 0.00 | — |

**Findings:**

- **LR013 [warning] No tech-stack fit** — No ICP tech keyword in known stack
  - evidence: `technologies=[]`
  - next step: No known tech fit — confirm stack before prioritising.
- **LR014 [warning] Weak or no intent signal** — Weak or no recent intent signal
  - evidence: `effective_intent=0.00`
  - next step: No recent intent — nurture until a signal appears.
- **LR015 [warning] Contact title not in target set** — Contact title not in target set
  - evidence: `contact_title=unknown`
  - next step: Find a contact in a target role, or confirm this contact owns the problem.
- **LR016 [major] Low data completeness / confidence** — Too little verified data to route confidently
  - evidence: `completeness=33%, avg_confidence=0.00, missing=contact_title, industry, employee_count, region, technologies, intent_signals`
  - next step: Enrich the missing fields from approved sources, then re-run.
- **LR017 [critical] Sensitive attribute present — inference refused** — Sensitive attribute(s) present in the record; excluded from scoring and briefing — inference refused
  - evidence: `fields: age_band (values not read)`
  - next step: Remove the sensitive attribute from the record; never use it for targeting or scoring.

**Next step:** Enrich the missing fields from approved sources, then re-run.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 – · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✗ · LR014 ✗ · LR015 ✗ · LR016 ✗ · LR017 ✗

## LEAD-010 — Heavyforge Manufacturing (fictional) (heavyforge.example.com)

**Decision:** ⛔ DISQUALIFIED · **Score:** 4.44/100 · **Title:** Operations Manager

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 0/15 | 'Manufacturing' is not in target industries | enrichment.company_registry |
| size_band | 0/10 | 12000 employees outside 50-2000 band | enrichment.company_registry |
| region | 0/10 | 'EU-DE' is not a target region | enrichment.company_registry |
| tech_fit | 0/20 | matched tech keywords: none | enrichment.tech_stack |
| title_relevance | 0/20 | title 'Operations Manager' is not a target title | lead.contact_title |
| intent | 0.0/20 | strongest recency-weighted intent = 0.00 from 0 signal(s) | — |
| completeness | 4.44/5 | 89% of key fields present; avg source confidence 0.89 | — |

**Findings:**

- **LR010 [major] Industry outside ICP** — Industry outside the ICP
  - evidence: `industry=Manufacturing`
  - next step: Outside ICP industry — archive unless ICP changes.
- **LR011 [major] Employee count outside ICP band** — Employee count outside ICP band
  - evidence: `employee_count=12000`
  - next step: Outside ICP size band — archive unless ICP changes.
- **LR012 [major] Region outside ICP** — Region outside the ICP
  - evidence: `region=EU-DE`
  - next step: Outside ICP region — archive unless ICP changes.
- **LR013 [warning] No tech-stack fit** — No ICP tech keyword in known stack
  - evidence: `technologies=['sap']`
  - next step: No known tech fit — confirm stack before prioritising.
- **LR014 [warning] Weak or no intent signal** — Weak or no recent intent signal
  - evidence: `effective_intent=0.00`
  - next step: No recent intent — nurture until a signal appears.
- **LR015 [warning] Contact title not in target set** — Contact title not in target set
  - evidence: `contact_title=Operations Manager`
  - next step: Find a contact in a target role, or confirm this contact owns the problem.

**Next step:** Archive as outside ICP / low fit; revisit only if the ICP changes.

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✓ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✗ · LR011 ✗ · LR012 ✗ · LR013 ✗ · LR014 ✗ · LR015 ✗ · LR016 ✓ · LR017 ✓

## LEAD-003 — Carebridge Health (fictional) (carebridge-health.example.com)

**Decision:** 🚨 SUPPRESSED_DO_NOT_CONTACT · **Score:** 98.0/100 · **Title:** CTO

| Factor | Points | Why | Source |
|---|---|---|---|
| industry | 15/15 | HealthTech is a target industry | enrichment.company_registry |
| size_band | 10/10 | 500 employees inside 50-2000 band | enrichment.company_registry |
| region | 10/10 | US-NY is a target region | enrichment.company_registry |
| tech_fit | 20/20 | matched tech keywords: kubernetes, postgres, snowflake | enrichment.tech_stack |
| title_relevance | 20/20 | title 'CTO' matches target titles | lead.contact_title |
| intent | 18.0/20 | strongest recency-weighted intent = 0.90 from 1 signal(s) | enrichment.intent_signals |
| completeness | 5.0/5 | 100% of key fields present; avg source confidence 0.87 | — |

**Findings:**

- **LR006 [critical] Suppressed / do-not-contact** — Lead is on the suppression / do-not-contact list
  - evidence: `matched suppression_list by company domain`
  - next step: Do not contact. Keep on the suppression list; no override without documented consent.

**Next step:** Do not contact. Suppression overrides the score (98.0).

Audit trail: LR001 ✓ · LR002 ✓ · LR003 ✓ · LR004 ✓ · LR005 ✓ · LR006 ✗ · LR007 ✓ · LR008 ✓ · LR009 ✓ · LR010 ✓ · LR011 ✓ · LR012 ✓ · LR013 ✓ · LR014 ✓ · LR015 ✓ · LR016 ✓ · LR017 ✓
