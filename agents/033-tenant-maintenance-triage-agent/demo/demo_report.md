# Tenant Maintenance Triage Report

Reference time 2026-12-16 · 13 tickets · deterministic AG2-style role conversation · recommendations and drafts only — nothing dispatched, sent, or paid.

| Decision | Count |
|---|---|
| 🚨 EMERGENCY_ESCALATE | 1 |
| ♻️ DUPLICATE_OF_OPEN | 1 |
| 🛠️ NEEDS_INFO | 3 |
| 🏢 ROUTE_TO_PROPERTY_MANAGER | 1 |
| ↩️ VENDOR_CALLBACK | 1 |
| 🔍 ROOT_CAUSE_REVIEW | 1 |
| 🚐 DISPATCH_RECOMMENDED | 1 |
| 🗓️ SCHEDULE_RECOMMENDED | 4 |

## Conversation transcript

- **Intake**: 13 ticket(s) accepted; 0 personal-data field(s) dropped at intake.
- **Intake**: MT002 x1, MT003 x1, MT013 x1.
- **SafetyScreener**: MT004 emergencies x1, MT005 habitability x1.
- **TradeClassifier**: trades: T-001=plumbing, T-002=hvac, T-003=plumbing, T-004=plumbing, T-005=none, T-006=general/handyman, T-007=appliance, T-008=plumbing, T-009=appliance, T-010=plumbing, T-011=appliance, T-012=none, T-013=none
- **PriorityScorer**: bands: T-001=P0(77), T-002=P1(57), T-003=P3(34), T-004=P3(34), T-005=P4(15), T-006=P4(11), T-007=P3(30), T-008=P3(36), T-009=P3(30), T-010=P3(40), T-011=P2(35), T-012=P4(2), T-013=P4(23)
- **HistoryChecker**: MT001 duplicates x1, MT007 callbacks x1, MT011 repeats x1.
- **Coordinator**: decisions: T-001=EMERGENCY_ESCALATE, T-002=DISPATCH_RECOMMENDED, T-003=DUPLICATE_OF_OPEN, T-004=NEEDS_INFO, T-005=NEEDS_INFO, T-006=SCHEDULE_RECOMMENDED, T-007=VENDOR_CALLBACK, T-008=NEEDS_INFO, T-009=SCHEDULE_RECOMMENDED, T-010=ROOT_CAUSE_REVIEW, T-011=SCHEDULE_RECOMMENDED, T-012=ROUTE_TO_PROPERTY_MANAGER, T-013=SCHEDULE_RECOMMENDED. All dispatch/spend items are recommendations for human approval.

## Ranked tickets

| Ticket | Unit | Trade | Band | Score | Decision | Rules |
|---|---|---|---|---|---|---|
| T-001 | 4B | plumbing | P0 | 77 | 🚨 EMERGENCY_ESCALATE | MT004 |
| T-003 | 7C | plumbing | P3 | 34 | ♻️ DUPLICATE_OF_OPEN | MT001 |
| T-008 | 8A | plumbing | P3 | 36 | 🛠️ NEEDS_INFO | MT008, MT009 |
| T-004 | — | plumbing | P3 | 34 | 🛠️ NEEDS_INFO | MT002 |
| T-005 | 3D | — | P4 | 15 | 🛠️ NEEDS_INFO | MT003 |
| T-012 | 11E | — | P4 | 2 | 🏢 ROUTE_TO_PROPERTY_MANAGER | MT013 |
| T-007 | 6B | appliance | P3 | 30 | ↩️ VENDOR_CALLBACK | MT007 |
| T-010 | 9C | plumbing | P3 | 40 | 🔍 ROOT_CAUSE_REVIEW | MT011 |
| T-002 | 2A | hvac | P1 | 57 | 🚐 DISPATCH_RECOMMENDED | MT005 |
| T-011 | 10D | appliance | P2 | 35 | 🗓️ SCHEDULE_RECOMMENDED | MT012 |
| T-009 | 6C | appliance | P3 | 30 | 🗓️ SCHEDULE_RECOMMENDED | MT010 |
| T-013 | 12F | — | P4 | 23 | 🗓️ SCHEDULE_RECOMMENDED | MT014, MT015 |
| T-006 | 5A | general/handyman | P4 | 11 | 🗓️ SCHEDULE_RECOMMENDED | MT006 |

## T-001 — unit 4B

**Decision:** 🚨 EMERGENCY_ESCALATE · **Band:** P0 (emergency, SLA target 1h) · **Score:** 77/100 · **Trade:** plumbing · **Category:** gas-odor

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 40/40 | life-safety emergency (MT004) |
| tenant_impact | 20/20 | emergency — whole-unit impact |
| damage_risk | 15/15 | life-safety emergency |
| age | 2/10 | open 0.5h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT004 [critical] Life-safety emergency keywords** (SafetyScreener)
  - evidence: `emergency keyword(s) — gas: gas smell, rotten egg`
  - next step: Escalate to on-call human now; tenant safety instructions in draft. Agent does not call emergency services.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✗ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> URGENT safety message about 4B: please leave the unit now if you can do so safely. Call emergency services (911 in the US) and your gas utility from outside the unit. Do not operate light switches, appliances, or phones inside. Our on-call team has been alerted by this escalation draft for human action. This message does not confirm an arrival time.

**Draft work order (not dispatched):**

- scope: Strong gas smell near the stove, rotten egg odor getting worse
- access: permission to enter: yes; availability: tenant leaving unit now; pets secured: yes
- photos: 1 · estimate: None · cost approval required: False · human approval required: True

**Next step:** On-call human takes over now (emergency services/utility as needed); agent has not dispatched anyone.

## T-003 — unit 7C

**Decision:** ♻️ DUPLICATE_OF_OPEN · **Band:** P3 (routine, SLA target 168h) · **Score:** 34/100 · **Trade:** plumbing · **Category:** kitchen-sink-leak

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 10/40 | plumbing base risk |
| tenant_impact | 12/20 | plumbing base impact |
| damage_risk | 10/15 | leak/damage can worsen |
| age | 2/10 | open 1.8h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT001 [major] Duplicate of an open ticket** (HistoryChecker)
  - evidence: `open ticket OT-100 already covers unit 7C / kitchen-sink-leak`
  - next step: Link to the open ticket; update tenant on that ticket instead of opening a second work order.

**Audit trail:** MT001 ✗ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 ✓ · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 7C. We already have an open ticket (OT-100) covering this issue, so we have linked your update to it rather than opening a second one. We will confirm the appointment once it is scheduled.

**Draft work order (not dispatched):**

- scope: Water leaking under the kitchen sink, slow drip into a bucket
- access: permission to enter: yes; availability: any morning; pets secured: yes
- photos: 2 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human links ticket to the open one and updates tenant.

## T-008 — unit 8A

**Decision:** 🛠️ NEEDS_INFO · **Band:** P3 (routine, SLA target 168h) · **Score:** 36/100 · **Trade:** plumbing · **Category:** ceiling-leak

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 10/40 | plumbing base risk |
| tenant_impact | 12/20 | plumbing base impact |
| damage_risk | 10/15 | leak/damage can worsen |
| age | 4/10 | open 20.0h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT008 [major] Access information missing** (Coordinator)
  - evidence: `missing access info: permission to enter, availability window`
  - next step: Ask tenant for access details before scheduling in-unit work.
- **MT009 [warning] No photo evidence for leak/damage** (Coordinator)
  - evidence: `leak/damage reported (drip, stain) with no photos`
  - next step: Ask tenant for photos if safe to take; do not delay emergency/urgent handling for photos.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✗ · MT009 ✗ · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 8A. Before we can schedule a visit we need a little more information (see the questions from our team). Once we have it, we will confirm the appointment.

**Draft work order (not dispatched):**

- scope: Brown stain spreading on bathroom ceiling with a slow drip
- access: permission to enter: not stated; availability: not stated; pets secured: not stated
- photos: 0 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human asks tenant for the missing info; no dispatch yet.

## T-004 — unit (missing)

**Decision:** 🛠️ NEEDS_INFO · **Band:** P3 (routine, SLA target 168h) · **Score:** 34/100 · **Trade:** plumbing · **Category:** faucet-drip

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 10/40 | plumbing base risk |
| tenant_impact | 12/20 | plumbing base impact |
| damage_risk | 10/15 | leak/damage can worsen |
| age | 2/10 | open 3.0h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT002 [major] Unit missing** (Intake)
  - evidence: `no unit on ticket`
  - next step: Ask tenant which unit; do not dispatch without it.

**Audit trail:** MT001 – · MT002 ✗ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 – · MT008 – · MT009 ✓ · MT010 – · MT011 – · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for your unit. Before we can schedule a visit we need a little more information (see the questions from our team). Once we have it, we will confirm the appointment.

**Draft work order (not dispatched):**

- scope: Bathroom faucet drips constantly and the handle is loose
- access: permission to enter: yes; availability: afternoons; pets secured: yes
- photos: 1 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human asks tenant for the missing info; no dispatch yet.

## T-005 — unit 3D

**Decision:** 🛠️ NEEDS_INFO · **Band:** P4 (planned, SLA target 336h) · **Score:** 15/100 · **Trade:** unclassified · **Category:** unclassified

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 5/40 | unclassified base risk |
| tenant_impact | 5/20 | unclassified base impact |
| damage_risk | 3/15 | low worsening risk |
| age | 2/10 | open 3.3h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT003 [major] Description too short / vague** (Intake)
  - evidence: `description 'it is broken again' does not say what is wrong or where`
  - next step: Ask tenant what is broken, where, and since when.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✗ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 – · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 3D. Before we can schedule a visit we need a little more information (see the questions from our team). Once we have it, we will confirm the appointment.

**Draft work order (not dispatched):**

- scope: it is broken again
- access: permission to enter: yes; availability: evenings; pets secured: yes
- photos: 0 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human asks tenant for the missing info; no dispatch yet.

## T-012 — unit 11E

**Decision:** 🏢 ROUTE_TO_PROPERTY_MANAGER · **Band:** P4 (planned, SLA target 336h) · **Score:** 2/100 · **Trade:** unclassified · **Category:** out-of-scope

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 0/40 | out of scope |
| tenant_impact | 0/20 | out of scope |
| damage_risk | 0/15 | out of scope |
| age | 2/10 | open 3.8h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT013 [major] Out of scope (not maintenance)** (Intake)
  - evidence: `non-maintenance topic(s): rent, lease, noise, neighbor, renewal`
  - next step: Route to property manager; no work order.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 – · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✗ · MT014 – · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for your message about 11E. This looks like a property-management matter rather than a maintenance repair, so we have routed it to the property manager, who will follow up.

**Draft work order (not dispatched):**

- scope: Question about the rent increase, lease renewal terms, and neighbor noise at night
- access: permission to enter: yes; availability: evenings; pets secured: yes
- photos: 0 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Property manager handles; no maintenance work order.

## T-007 — unit 6B

**Decision:** ↩️ VENDOR_CALLBACK · **Band:** P3 (routine, SLA target 168h) · **Score:** 30/100 · **Trade:** appliance · **Category:** dishwasher-drain

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 6/40 | appliance base risk |
| tenant_impact | 10/20 | appliance base impact |
| damage_risk | 5/15 | appliance deterioration |
| age | 2/10 | open 1.2h at reference time |
| repeat_history | 7/10 | recent repair / warranty (MT007) |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT007 [major] Recent repair / warranty callback** (HistoryChecker)
  - evidence: `same unit/trade repaired recently (completed 2026-11-26, warranty until 2027-02-26) by Example Appliance Co (fictional)`
  - next step: Route as vendor callback under warranty; human confirms warranty terms before any new spend.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✗ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 6B. We have logged it as P3 (routine) priority with a target response window of 168 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: Dishwasher not draining again, standing water in the bottom
- access: permission to enter: yes; availability: weekdays 9-5; pets secured: yes
- photos: 1 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human confirms warranty and books vendor callback.

## T-010 — unit 9C

**Decision:** 🔍 ROOT_CAUSE_REVIEW · **Band:** P3 (routine, SLA target 168h) · **Score:** 40/100 · **Trade:** plumbing · **Category:** bathroom-clog

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 10/40 | plumbing base risk |
| tenant_impact | 12/20 | plumbing base impact |
| damage_risk | 6/15 | can worsen if left |
| age | 2/10 | open 0.9h at reference time |
| repeat_history | 10/10 | 2 prior same-category repairs in window (MT011) |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT011 [major] Repeat issue — root-cause review** (HistoryChecker)
  - evidence: `2 prior 'bathroom-clog' repairs at unit 9C within 180 days (occurrence 3)`
  - next step: Root-cause review before another like-for-like repair; human decides scope.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✗ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 9C. We have logged it as P3 (routine) priority with a target response window of 168 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: Bathtub drain clogged again, water backing up slowly
- access: permission to enter: yes; availability: weekdays 9-5; pets secured: yes
- photos: 1 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human reviews root cause before approving repair scope.

## T-002 — unit 2A

**Decision:** 🚐 DISPATCH_RECOMMENDED · **Band:** P1 (urgent, SLA target 24h) · **Score:** 57/100 · **Trade:** hvac · **Category:** no-heat

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 34/40 | habitability-urgent (MT005) |
| tenant_impact | 18/20 | essential service / security lost |
| damage_risk | 3/15 | low worsening risk |
| age | 2/10 | open 6.0h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT005 [major] Habitability-urgent condition** (SafetyScreener)
  - evidence: `habitability condition(s): no heat`
  - next step: Urgent (P1) handling; human approves dispatch.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✗ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 2A. We have logged it as P1 (urgent) priority with a target response window of 24 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: No heat since last night, furnace blowing cold air, unit getting colder
- access: permission to enter: yes; availability: weekdays 9-5; pets secured: yes
- photos: 0 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human approves and dispatches; recommendation only.

## T-011 — unit 10D

**Decision:** 🗓️ SCHEDULE_RECOMMENDED · **Band:** P2 (high, SLA target 72h) · **Score:** 35/100 · **Trade:** appliance · **Category:** refrigerator-cooling

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 6/40 | appliance base risk |
| tenant_impact | 14/20 | essential appliance affected |
| damage_risk | 8/15 | food/water damage risk |
| age | 2/10 | open 1.9h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 5/5 | tenant stated essential-service dependency (MT012) |

**Findings:**
- **MT012 [major] Tenant-stated essential-service dependency** (PriorityScorer)
  - evidence: `tenant stated an essential-service dependency (taken as stated; no diagnosis recorded)`
  - next step: Escalate one priority band; human confirms handling. Do not record medical details.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✗ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 10D. We have logged it as P2 (high) priority with a target response window of 72 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: Refrigerator not cooling and food is spoiling
- access: permission to enter: yes; availability: any time today; pets secured: yes
- photos: 1 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human approves and schedules; recommendation only.

## T-009 — unit 6C

**Decision:** 🗓️ SCHEDULE_RECOMMENDED · **Band:** P3 (routine, SLA target 168h) · **Score:** 30/100 · **Trade:** appliance · **Category:** water-heater-replacement

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 6/40 | appliance base risk |
| tenant_impact | 14/20 | essential appliance affected |
| damage_risk | 8/15 | food/water damage risk |
| age | 2/10 | open 2.4h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT010 [warning] Estimate above approval threshold** (Coordinator)
  - evidence: `estimate $1,600 exceeds approval threshold $500`
  - next step: Manager approval required before authorising spend; agent authorises nothing.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 ✓ · MT010 ✗ · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 6C. We have logged it as P3 (routine) priority with a target response window of 168 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: Water heater rumbling with rusty hot water, replacement estimate attached
- access: permission to enter: yes; availability: any morning; pets secured: yes
- photos: 1 · estimate: 1600.0 · cost approval required: True · human approval required: True

**Next step:** Human approves and schedules; recommendation only.

## T-013 — unit 12F

**Decision:** 🗓️ SCHEDULE_RECOMMENDED · **Band:** P4 (planned, SLA target 336h) · **Score:** 23/100 · **Trade:** unclassified · **Category:** unclassified

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 5/40 | unclassified base risk |
| tenant_impact | 5/20 | unclassified base impact |
| damage_risk | 3/15 | low worsening risk |
| age | 10/10 | open 432.0h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT014 [warning] Trade could not be classified** (TradeClassifier)
  - evidence: `no trade keywords matched`
  - next step: Human triages trade from description/photos.
- **MT015 [warning] SLA age risk for priority band** (PriorityScorer)
  - evidence: `open 432.0h exceeds P4 SLA target 336h`
  - next step: Expedite or update tenant today; SLA already at risk.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✓ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✗ · MT015 ✗

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 12F. We have logged it as P4 (planned) priority with a target response window of 336 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: The thing near the window makes a weird sound sometimes and looks off
- access: permission to enter: yes; availability: weekends; pets secured: yes
- photos: 1 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human approves and schedules; recommendation only.

## T-006 — unit 5A

**Decision:** 🗓️ SCHEDULE_RECOMMENDED · **Band:** P4 (planned, SLA target 336h) · **Score:** 11/100 · **Trade:** general/handyman · **Category:** light-bulb

| Factor | Points | Why |
|---|---|---|
| safety_habitability | 4/40 | general/handyman base risk |
| tenant_impact | 4/20 | general/handyman base impact |
| damage_risk | 1/15 | cosmetic / consumable |
| age | 2/10 | open 4.7h at reference time |
| repeat_history | 0/10 | no recent same-category history |
| essential_dependency | 0/5 | none stated |

**Findings:**
- **MT006 [warning] Possibly tenant-responsibility item (human decides; never auto-charged)** (TradeClassifier)
  - evidence: `possibly tenant-responsibility: light bulb, bulb burned out`
  - next step: Flag for human/lease review. Never auto-charge; no charge is created by this agent.

**Audit trail:** MT001 ✓ · MT002 ✓ · MT003 ✓ · MT004 ✓ · MT005 ✓ · MT006 ✗ · MT007 ✓ · MT008 ✓ · MT009 – · MT010 – · MT011 ✓ · MT012 ✓ · MT013 ✓ · MT014 ✓ · MT015 ✓

**Draft tenant update (human reviews before sending):**

> Thanks for reporting this for 5A. We have logged it as P4 (planned) priority with a target response window of 336 hours. That is a target, not a confirmed appointment — we will confirm the actual visit time once a technician is scheduled, and any cost will be confirmed with you before work begins.

**Draft work order (not dispatched):**

- scope: Living room light bulb burned out, need a replacement bulb
- access: permission to enter: yes; availability: weekends; pets secured: yes
- photos: 0 · estimate: None · cost approval required: False · human approval required: True

**Next step:** Human approves and schedules; recommendation only.
