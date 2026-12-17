"""AG2-style conversation roles as deterministic functions.

Each role is a plain ``state -> state`` function over shared state,
mirroring an AG2 GroupChat: Intake -> SafetyScreener ->
TradeClassifier -> PriorityScorer -> HistoryChecker -> Coordinator.
The same roles are wired as real AG2 agents in ag2_adapter.py.
Keyword matching is word-boundary aware and negation-aware for
safety patterns ("no gas smell" does not trigger MT004).
"""
from __future__ import annotations

import re
from datetime import timedelta

from .data import parse_time
from .models import (BANDS, RULES, AuditEntry, Decision, Finding,
                     ScoreFactor, TicketResult, TriageState,
                     band_for_score)

# ------------------------------------------------------------------
# Keyword tables
# ------------------------------------------------------------------
# hazard -> emergency phrases (MT004)
EMERGENCY_PATTERNS: dict[str, list[str]] = {
    "gas": ["gas smell", "smell of gas", "gas leak", "rotten egg"],
    "carbon_monoxide": ["carbon monoxide alarm", "co alarm",
                        "carbon monoxide leak",
                        "carbon monoxide detected"],
    "fire": ["fire", "flames", "smoke coming", "smoke filling",
             "burning smell", "electrical burning"],
    "electrical": ["sparking", "sparks flying", "exposed wire",
                   "arcing"],
    "water": ["burst pipe", "pipe burst", "flooding", "flooded",
              "water pouring", "gushing water"],
}

HABITABILITY_PATTERNS = [
    "no heat", "heat is out", "heater not working",
    "furnace not working", "no water", "no running water",
    "water shut off", "sewage backup", "sewage backing",
    "raw sewage", "broken lock", "lock is broken", "lock broken",
    "door won't lock", "door wont lock", "cannot lock", "can't lock",
    "no hot water", "hot water is out",
    "water heater not working", "water heater stopped",
    "no electricity", "no power in the unit",
]

TRADE_KEYWORDS: list[tuple[str, list[str]]] = [
    ("plumbing", ["leak", "leaking", "drip", "drips", "dripping", "faucet",
                  "sink", "toilet", "drain", "clog", "clogged",
                  "pipe", "sewer", "sewage", "bathtub", "shower head",
                  "tap", "taps", "flush", "gas smell", "gas leak",
                  "water pressure", "flooding", "burst pipe"]),
    ("electrical", ["outlet", "breaker", "sparking", "power outage",
                    "no power", "light switch", "wiring",
                    "exposed wire", "circuit", "gfci", "flickering"]),
    ("hvac", ["furnace", "thermostat", "air conditioner", "ac unit",
              "hvac", "heating", "pilot light", "no heat",
              "heat pump"]),
    ("appliance", ["refrigerator", "fridge", "dishwasher", "oven",
                   "stove", "microwave", "washer", "washing machine",
                   "dryer", "water heater", "garbage disposal",
                   "freezer"]),
    ("locksmith/security", ["lock", "deadbolt", "key fob",
                            "locked out", "key stuck", "won't lock"]),
    ("pest", ["roach", "cockroach", "ants", "bed bug", "bed bugs",
              "mice", "mouse", "rats", "wasps", "termites", "pest"]),
    ("exterior/roofing", ["roof", "gutter", "siding", "shingles",
                          "fence", "driveway", "balcony railing",
                          "exterior wall"]),
    ("common-area", ["hallway", "lobby", "stairwell", "elevator",
                     "parking garage", "laundry room", "common area",
                     "corridor", "pool deck"]),
    ("general/handyman", ["light bulb", "bulb", "drywall",
                          "door hinge", "cabinet", "blinds",
                          "window screen", "smoke detector",
                          "caulk", "paint peeling", "closet door",
                          "carbon monoxide detector"]),
]

OUT_OF_SCOPE_PATTERNS = [
    "rent", "lease", "deposit", "eviction", "noise", "neighbor",
    "neighbour", "parking permit", "renewal", "pet policy",
    "late fee", "move out", "move-out",
]

TENANT_RESPONSIBILITY_PATTERNS = [
    "light bulb", "burned out bulb", "bulb burned out", "wipes",
    "hair clog", "detector battery", "thermostat battery",
]

VAGUE_PHRASES = [
    "broken", "not working", "it broke", "help", "issue", "problem",
    "something wrong", "needs fixing", "please fix", "doesn't work",
    "doesnt work", "stopped working",
]

LEAK_DAMAGE_PATTERNS = [
    "leak", "leaking", "drip", "drips", "dripping", "stain",
    "mold", "crack",
    "damage", "flooding", "burst", "rust", "rusty",
]

_NEGATIONS = {"no", "not", "never", "without", "isn't", "isnt",
              "don't", "dont", "doesn't", "doesnt", "nope", "none"}


def _pattern_re(phrase: str) -> re.Pattern:
    return re.compile(r"\b" + re.escape(phrase) + r"\b")


def find_phrases(text: str, phrases: list[str],
                 negation_aware: bool = False) -> list[str]:
    """Word-boundary phrase matches; optionally skip negated ones."""
    lowered = text.lower()
    hits = []
    for phrase in phrases:
        for m in _pattern_re(phrase).finditer(lowered):
            if negation_aware:
                before = re.findall(r"[a-z']+", lowered[:m.start()])
                if any(w in _NEGATIONS for w in before[-4:]):
                    continue
            hits.append(phrase)
            break
    return hits


def emergency_hazards(description: str) -> dict[str, list[str]]:
    hazards: dict[str, list[str]] = {}
    for hazard, phrases in EMERGENCY_PATTERNS.items():
        hits = find_phrases(description, phrases, negation_aware=True)
        # A scheduled fire-alarm test/drill is not a fire.
        if hazard == "fire" and hits == ["fire"] and find_phrases(
                description, ["fire alarm test", "fire drill"]):
            hits = []
        if hits:
            hazards[hazard] = hits
    return hazards


def classify_trade(description: str) -> tuple[str | None, list[str]]:
    """Keyword trade classification; most keyword hits wins."""
    # Mask "water heater" so hvac "heating"-family words don't steal it.
    text = description.lower()
    best_trade, best_hits = None, []
    for trade, keywords in TRADE_KEYWORDS:
        hits = find_phrases(text, keywords)
        if len(hits) > len(best_hits):
            best_trade, best_hits = trade, hits
    return best_trade, best_hits


def _norm(value) -> str:
    return str(value or "").strip().lower()


# ------------------------------------------------------------------
# Finding / audit helpers
# ------------------------------------------------------------------
def _add(result: TicketResult, rule_id: str, evidence: str,
         next_step: str) -> None:
    role, title, severity = RULES[rule_id]
    result.findings.append(Finding(rule_id, title, severity, role,
                                   evidence, next_step))
    result.audit.append(AuditEntry(rule_id, role, "fail", evidence))


def _pass(result: TicketResult, rule_id: str, note: str = "") -> None:
    result.audit.append(AuditEntry(rule_id, RULES[rule_id][0],
                                   "pass", note))


def _skip(result: TicketResult, rule_id: str, note: str) -> None:
    result.audit.append(AuditEntry(rule_id, RULES[rule_id][0],
                                   "skipped", note))


def _transcript(state: TriageState, role: str, message: str) -> None:
    if role not in state.roles_run:
        state.roles_run.append(role)
    state.transcript.append({"role": role, "message": message})


def _count(state: TriageState, rule_id: str) -> int:
    return sum(1 for r in state.results if rule_id in r.rule_ids)


# ------------------------------------------------------------------
# Role 1b — Intake checks (MT002, MT003, MT013)
# ------------------------------------------------------------------
def intake_checks(state: TriageState) -> TriageState:
    for r in state.results:
        t = r.ticket
        if t.unit is None:
            _add(r, "MT002", "no unit on ticket",
                 "Ask tenant which unit; do not dispatch without it.")
        else:
            _pass(r, "MT002")
        trade, _ = classify_trade(t.description)
        hazards = emergency_hazards(t.description)
        habitability = find_phrases(t.description,
                                    HABITABILITY_PATTERNS,
                                    negation_aware=True)
        words = re.findall(r"[a-z']+", t.description.lower())
        vague_hits = find_phrases(t.description, VAGUE_PHRASES)
        clear_signal = bool(trade or hazards or habitability)
        if not t.description or (not clear_signal and
                                 (len(words) < 4 or vague_hits)):
            _add(r, "MT003",
                 f"description {t.description!r} does not say what "
                 "is wrong or where",
                 "Ask tenant what is broken, where, and since when.")
        else:
            _pass(r, "MT003")
        scope_hits = find_phrases(t.description, OUT_OF_SCOPE_PATTERNS)
        if scope_hits and not clear_signal:
            _add(r, "MT013",
                 f"non-maintenance topic(s): {', '.join(scope_hits)}",
                 "Route to property manager; no work order.")
        else:
            _pass(r, "MT013")
    _transcript(state, "Intake",
                f"MT002 x{_count(state, 'MT002')}, "
                f"MT003 x{_count(state, 'MT003')}, "
                f"MT013 x{_count(state, 'MT013')}.")
    return state


# ------------------------------------------------------------------
# Role 2 — SafetyScreener (MT004, MT005)
# ------------------------------------------------------------------
def safety_screener(state: TriageState) -> TriageState:
    for r in state.results:
        hazards = emergency_hazards(r.ticket.description)
        r.hazards = sorted(hazards)
        if hazards:
            evidence = "; ".join(
                f"{h}: {', '.join(hits)}"
                for h, hits in sorted(hazards.items()))
            _add(r, "MT004", f"emergency keyword(s) — {evidence}",
                 "Escalate to on-call human now; tenant safety "
                 "instructions in draft. Agent does not call "
                 "emergency services.")
        else:
            _pass(r, "MT004")
        habitability = find_phrases(r.ticket.description,
                                    HABITABILITY_PATTERNS,
                                    negation_aware=True)
        if habitability and not hazards:
            _add(r, "MT005",
                 f"habitability condition(s): "
                 f"{', '.join(habitability)}",
                 "Urgent (P1) handling; human approves dispatch.")
        elif habitability:
            _pass(r, "MT005", "subsumed by MT004 emergency")
        else:
            _pass(r, "MT005")
    _transcript(state, "SafetyScreener",
                f"MT004 emergencies x{_count(state, 'MT004')}, "
                f"MT005 habitability x{_count(state, 'MT005')}.")
    return state


# ------------------------------------------------------------------
# Role 3 — TradeClassifier (MT006, MT014)
# ------------------------------------------------------------------
def trade_classifier(state: TriageState) -> TriageState:
    for r in state.results:
        t = r.ticket
        trade, hits = classify_trade(t.description)
        out_of_scope = "MT013" in r.rule_ids
        vague = "MT003" in r.rule_ids
        if out_of_scope:
            r.trade = None
            r.category = t.category_hint or "out-of-scope"
            _skip(r, "MT014", "out of scope — no trade needed")
        elif vague and trade is None:
            r.trade = None
            r.category = t.category_hint or "unclassified"
            _skip(r, "MT014",
                  "description too vague to classify (MT003)")
        elif trade is None:
            r.trade = None
            r.category = t.category_hint or "unclassified"
            _add(r, "MT014", "no trade keywords matched",
                 "Human triages trade from description/photos.")
        else:
            r.trade = trade
            r.category = t.category_hint or trade
            _pass(r, "MT014", f"{trade} via {', '.join(hits)}")
        resp_hits = find_phrases(t.description,
                                 TENANT_RESPONSIBILITY_PATTERNS)
        if resp_hits and not out_of_scope:
            _add(r, "MT006",
                 f"possibly tenant-responsibility: "
                 f"{', '.join(resp_hits)}",
                 "Flag for human/lease review. Never auto-charge; "
                 "no charge is created by this agent.")
        else:
            _pass(r, "MT006")
    _transcript(state, "TradeClassifier",
                "trades: " + ", ".join(
                    f"{r.ticket.ticket_id}={r.trade or 'none'}"
                    for r in state.results))
    return state


# ------------------------------------------------------------------
# History helpers (shared by PriorityScorer signal + HistoryChecker)
# ------------------------------------------------------------------
def _history_for(state: TriageState, r: TicketResult) -> list[dict]:
    if r.ticket.unit is None:
        return []
    return [h for h in state.repair_history
            if _norm(h.get("unit")) == _norm(r.ticket.unit)]


def _completed_at(entry: dict):
    if entry.get("completed_at"):
        return parse_time(entry["completed_at"],
                          "repair_history.completed_at")
    return None


def _repeat_priors(state: TriageState, r: TicketResult) -> list[dict]:
    cutoff = state.reference_time - timedelta(
        days=state.policy.repeat_window_days)
    priors = []
    for h in _history_for(state, r):
        done = _completed_at(h)
        if done and done >= cutoff and _norm(h.get("category")) == \
                _norm(r.category):
            priors.append(h)
    return priors


def _callback_match(state: TriageState,
                    r: TicketResult) -> dict | None:
    cutoff = state.reference_time - timedelta(
        days=state.policy.warranty_callback_days)
    for h in _history_for(state, r):
        appliance = _norm(h.get("appliance"))
        same_appliance = bool(appliance) and (
            appliance in r.ticket.description.lower()
            or appliance in _norm(r.category))
        same_trade = bool(r.trade) and _norm(h.get("trade")) == \
            _norm(r.trade)
        if not (same_appliance or same_trade):
            continue
        done = _completed_at(h)
        warranty_until = (parse_time(h["warranty_until"],
                                     "repair_history.warranty_until")
                          if h.get("warranty_until") else None)
        if (done and done >= cutoff) or (
                warranty_until
                and warranty_until >= state.reference_time):
            return h
    return None


# ------------------------------------------------------------------
# Role 4 — PriorityScorer (score/band, MT012, MT015)
# ------------------------------------------------------------------
_SAFETY_BASE = {
    "plumbing": 10, "electrical": 12, "hvac": 10, "appliance": 6,
    "locksmith/security": 12, "pest": 8, "general/handyman": 4,
    "exterior/roofing": 6, "common-area": 4, None: 5,
}
_IMPACT_BASE = {
    "plumbing": 12, "electrical": 10, "hvac": 10, "appliance": 10,
    "locksmith/security": 12, "pest": 8, "general/handyman": 4,
    "exterior/roofing": 6, "common-area": 6, None: 5,
}
_ESSENTIAL_APPLIANCES = ["refrigerator", "fridge", "freezer",
                         "water heater", "oven", "stove"]


def _score(state: TriageState, r: TicketResult) -> None:
    t = r.ticket
    rules = set(r.rule_ids)
    out_of_scope = "MT013" in rules
    factors: list[ScoreFactor] = []

    if "MT004" in rules:
        safety, why = 40.0, "life-safety emergency (MT004)"
    elif "MT005" in rules:
        safety, why = 34.0, "habitability-urgent (MT005)"
    elif out_of_scope:
        safety, why = 0.0, "out of scope"
    else:
        safety = float(_SAFETY_BASE[r.trade])
        why = f"{r.trade or 'unclassified'} base risk"
    factors.append(ScoreFactor("safety_habitability", safety, 40, why))

    if "MT004" in rules:
        impact, why = 20.0, "emergency — whole-unit impact"
    elif "MT005" in rules:
        impact, why = 18.0, "essential service / security lost"
    elif out_of_scope:
        impact, why = 0.0, "out of scope"
    elif find_phrases(t.description, _ESSENTIAL_APPLIANCES):
        impact, why = 14.0, "essential appliance affected"
    elif r.trade == "hvac" and find_phrases(
            t.description, ["not cooling", "no heat"]):
        impact, why = 12.0, "heating/cooling not working"
    elif r.trade == "exterior/roofing" and find_phrases(
            t.description, ["leak", "leaking"]):
        impact, why = 12.0, "exterior leak"
    else:
        impact = float(_IMPACT_BASE[r.trade])
        why = f"{r.trade or 'unclassified'} base impact"
    factors.append(ScoreFactor("tenant_impact", impact, 20, why))

    desc = t.description.lower()
    if "MT004" in rules:
        damage, why = 15.0, "life-safety emergency"
    elif out_of_scope:
        damage, why = 0.0, "out of scope"
    elif find_phrases(desc, ["flooding", "burst", "sewage",
                             "sparking"]):
        damage, why = 15.0, "active water/sewage/electrical hazard"
    elif find_phrases(desc, ["leak", "leaking", "drip", "drips", "dripping",
                             "stain", "mold", "crack"]):
        damage, why = 10.0, "leak/damage can worsen"
    elif find_phrases(desc, _ESSENTIAL_APPLIANCES):
        damage, why = 8.0, "food/water damage risk"
    elif find_phrases(desc, ["clog", "clogged"]) or r.trade == "pest":
        damage, why = 6.0, "can worsen if left"
    elif r.trade == "appliance":
        damage, why = 5.0, "appliance deterioration"
    elif find_phrases(desc, ["light bulb", "paint peeling", "bulb"]):
        damage, why = 1.0, "cosmetic / consumable"
    else:
        damage, why = 3.0, "low worsening risk"
    factors.append(ScoreFactor("damage_risk", damage, 15, why))

    age = r.age_hours
    age_pts = (10.0 if age >= 168 else 8.0 if age >= 72 else
               6.0 if age >= 24 else 4.0 if age >= 8 else 2.0)
    factors.append(ScoreFactor(
        "age", age_pts, 10, f"open {age:.1f}h at reference time"))

    priors = _repeat_priors(state, r)
    if len(priors) + 1 >= state.policy.repeat_threshold:
        repeat_pts, why = 10.0, (f"{len(priors)} prior same-category "
                                 "repairs in window (MT011)")
    elif _callback_match(state, r):
        repeat_pts, why = 7.0, "recent repair / warranty (MT007)"
    elif priors:
        repeat_pts, why = 4.0, "1 prior same-category repair"
    else:
        repeat_pts, why = 0.0, "no recent same-category history"
    factors.append(ScoreFactor("repeat_history", repeat_pts, 10, why))

    essential_pts = 5.0 if t.essential_service_dependency else 0.0
    factors.append(ScoreFactor(
        "essential_dependency", essential_pts, 5,
        "tenant stated essential-service dependency (MT012)"
        if essential_pts else "none stated"))

    r.score_factors = factors
    r.score = round(sum(f.points for f in factors), 2)


def priority_scorer(state: TriageState) -> TriageState:
    for r in state.results:
        if r.ticket.essential_service_dependency:
            _add(r, "MT012",
                 "tenant stated an essential-service dependency "
                 "(taken as stated; no diagnosis recorded)",
                 "Escalate one priority band; human confirms "
                 "handling. Do not record medical details.")
        else:
            _pass(r, "MT012")
        _score(state, r)
        band = band_for_score(r.score)
        rules = set(r.rule_ids)
        if "MT005" in rules and band in ("P2", "P3", "P4"):
            band = "P1"  # habitability floor
        if "MT012" in rules and band in ("P2", "P3", "P4"):
            band = {"P2": "P1", "P3": "P2", "P4": "P3"}[band]
        if "MT004" in rules:
            band = "P0"  # emergency floor
        r.band = band
        if r.age_hours > BANDS[band][1]:
            _add(r, "MT015",
                 f"open {r.age_hours:.1f}h exceeds {band} SLA "
                 f"target {BANDS[band][1]}h",
                 "Expedite or update tenant today; SLA already "
                 "at risk.")
        else:
            _pass(r, "MT015",
                  f"open {r.age_hours:.1f}h within {band} target "
                  f"{BANDS[band][1]}h")
    _transcript(state, "PriorityScorer",
                "bands: " + ", ".join(
                    f"{r.ticket.ticket_id}={r.band}({r.score:g})"
                    for r in state.results))
    return state


# ------------------------------------------------------------------
# Role 5 — HistoryChecker (MT001, MT007, MT011)
# ------------------------------------------------------------------
def history_checker(state: TriageState) -> TriageState:
    for r in state.results:
        t = r.ticket
        if t.unit is None:
            _skip(r, "MT001", "no unit to match against open tickets")
            _skip(r, "MT007", "no unit to match repair history")
            _skip(r, "MT011", "no unit to match repair history")
            continue
        duplicate = None
        for o in state.open_tickets:
            if _norm(o.get("status") or "open") not in (
                    "open", "in_progress", "in progress"):
                continue
            if _norm(o.get("unit")) != _norm(t.unit):
                continue
            same_category = bool(o.get("category")) and \
                _norm(o.get("category")) == _norm(r.category)
            same_trade = bool(r.trade) and \
                _norm(o.get("trade")) == _norm(r.trade)
            if same_category or same_trade:
                duplicate = o
                break
        if duplicate:
            r.duplicate_of = str(duplicate.get("id") or "?")
            _add(r, "MT001",
                 f"open ticket {r.duplicate_of} already covers unit "
                 f"{t.unit} / {r.category}",
                 "Link to the open ticket; update tenant on that "
                 "ticket instead of opening a second work order.")
        else:
            _pass(r, "MT001")

        callback = _callback_match(state, r)
        if callback:
            done = _completed_at(callback)
            detail = (f"completed {done.date().isoformat()}"
                      if done else "warranty on file")
            if callback.get("warranty_until"):
                detail += f", warranty until " \
                          f"{callback['warranty_until']}"
            vendor = callback.get("vendor")
            _add(r, "MT007",
                 f"same unit/trade repaired recently ({detail})"
                 + (f" by {vendor}" if vendor else ""),
                 "Route as vendor callback under warranty; human "
                 "confirms warranty terms before any new spend.")
        else:
            _pass(r, "MT007")

        priors = _repeat_priors(state, r)
        if len(priors) + 1 >= state.policy.repeat_threshold:
            _add(r, "MT011",
                 f"{len(priors)} prior '{r.category}' repairs at "
                 f"unit {t.unit} within "
                 f"{state.policy.repeat_window_days} days "
                 f"(occurrence {len(priors) + 1})",
                 "Root-cause review before another like-for-like "
                 "repair; human decides scope.")
        else:
            _pass(r, "MT011")
    _transcript(state, "HistoryChecker",
                f"MT001 duplicates x{_count(state, 'MT001')}, "
                f"MT007 callbacks x{_count(state, 'MT007')}, "
                f"MT011 repeats x{_count(state, 'MT011')}.")
    return state


# ------------------------------------------------------------------
# Role 6 — Coordinator / Drafter (MT008, MT009, MT010, decision)
# ------------------------------------------------------------------
_DECISION_NEXT_STEP = {
    Decision.EMERGENCY_ESCALATE:
        "On-call human takes over now (emergency services/utility "
        "as needed); agent has not dispatched anyone.",
    Decision.DUPLICATE_OF_OPEN:
        "Human links ticket to the open one and updates tenant.",
    Decision.NEEDS_INFO:
        "Human asks tenant for the missing info; no dispatch yet.",
    Decision.ROUTE_TO_PROPERTY_MANAGER:
        "Property manager handles; no maintenance work order.",
    Decision.VENDOR_CALLBACK:
        "Human confirms warranty and books vendor callback.",
    Decision.ROOT_CAUSE_REVIEW:
        "Human reviews root cause before approving repair scope.",
    Decision.DISPATCH_RECOMMENDED:
        "Human approves and dispatches; recommendation only.",
    Decision.SCHEDULE_RECOMMENDED:
        "Human approves and schedules; recommendation only.",
}


def _decide(r: TicketResult) -> Decision:
    rules = set(r.rule_ids)
    if "MT004" in rules:
        return Decision.EMERGENCY_ESCALATE
    if "MT001" in rules:
        return Decision.DUPLICATE_OF_OPEN
    if rules & {"MT002", "MT003", "MT008"}:
        return Decision.NEEDS_INFO
    if "MT013" in rules:
        return Decision.ROUTE_TO_PROPERTY_MANAGER
    if "MT007" in rules:
        return Decision.VENDOR_CALLBACK
    if "MT011" in rules:
        return Decision.ROOT_CAUSE_REVIEW
    if r.band in ("P0", "P1"):
        return Decision.DISPATCH_RECOMMENDED
    return Decision.SCHEDULE_RECOMMENDED


def _tenant_draft(r: TicketResult) -> str:
    t = r.ticket
    unit = t.unit or "your unit"
    if r.decision is Decision.EMERGENCY_ESCALATE:
        lines = [
            f"URGENT safety message about {unit}: please leave the "
            "unit now if you can do so safely."]
        if "gas" in r.hazards or "carbon_monoxide" in r.hazards:
            lines.append(
                "Call emergency services (911 in the US) and your "
                "gas utility from outside the unit. Do not operate "
                "light switches, appliances, or phones inside.")
        if "fire" in r.hazards or "electrical" in r.hazards:
            lines.append(
                "Call emergency services (911 in the US) from a "
                "safe location. Do not use water on an electrical "
                "fire and do not re-enter until cleared.")
        if "water" in r.hazards:
            lines.append(
                "If you can do so safely, shut off the water valve; "
                "keep clear of electrical outlets near the water "
                "and call emergency services if anyone is at risk.")
        lines.append(
            "Our on-call team has been alerted by this escalation "
            "draft for human action. This message does not confirm "
            "an arrival time.")
        return " ".join(lines)
    if r.decision is Decision.DUPLICATE_OF_OPEN:
        return (f"Thanks for reporting this for {unit}. We already "
                f"have an open ticket ({r.duplicate_of}) covering "
                "this issue, so we have linked your update to it "
                "rather than opening a second one. We will confirm "
                "the appointment once it is scheduled.")
    if r.decision is Decision.NEEDS_INFO:
        return (f"Thanks for reporting this for {unit}. Before we "
                "can schedule a visit we need a little more "
                "information (see the questions from our team). "
                "Once we have it, we will confirm the appointment.")
    if r.decision is Decision.ROUTE_TO_PROPERTY_MANAGER:
        return (f"Thanks for your message about {unit}. This looks "
                "like a property-management matter rather than a "
                "maintenance repair, so we have routed it to the "
                "property manager, who will follow up.")
    label, sla = BANDS[r.band]
    return (f"Thanks for reporting this for {unit}. We have logged "
            f"it as {r.band} ({label}) priority with a target "
            f"response window of {sla} hours. That is a target, "
            "not a confirmed appointment — we will confirm the "
            "actual visit time once a technician is scheduled, "
            "and any cost will be confirmed with you before work "
            "begins.")


def _work_order_draft(r: TicketResult) -> dict:
    t = r.ticket
    access_notes = []
    if t.permission_to_enter is True:
        access_notes.append("permission to enter: yes")
    elif t.permission_to_enter is False:
        access_notes.append("permission to enter: NO — tenant must "
                            "be present / re-confirm")
    else:
        access_notes.append("permission to enter: not stated")
    access_notes.append(f"availability: {t.availability or 'not stated'}")
    if t.pets_secured is True:
        access_notes.append("pets secured: yes")
    elif t.pets_secured is False:
        access_notes.append("pets secured: NO — resolve before entry")
    else:
        access_notes.append("pets secured: not stated")
    return {
        "ticket_id": t.ticket_id,
        "unit": t.unit,
        "trade": r.trade,
        "category": r.category,
        "priority_band": r.band,
        "sla_target_hours": BANDS[r.band][1],
        "scope": t.description,
        "access_notes": access_notes,
        "photo_count": t.photo_count,
        "estimated_cost_usd": t.estimated_cost_usd,
        "cost_approval_required": r.cost_approval_required,
        "human_approval_required": True,
        "status": "DRAFT — not dispatched; a human must approve "
                  "dispatch and any spend",
    }


def coordinator(state: TriageState) -> TriageState:
    for r in state.results:
        t = r.ticket
        rules = set(r.rule_ids)
        in_unit = r.trade not in ("exterior/roofing", "common-area")
        if t.unit is None:
            _skip(r, "MT008", "no unit — access assessed after MT002")
        elif "MT013" in rules:
            _skip(r, "MT008", "out of scope — no in-unit work")
        elif not in_unit:
            _skip(r, "MT008", f"{r.trade} work needs no unit access")
        else:
            missing = []
            if t.permission_to_enter is not True:
                missing.append("permission to enter")
            if not t.availability:
                missing.append("availability window")
            if t.pets_secured is False:
                missing.append("pets secured")
            if missing:
                _add(r, "MT008",
                     "missing access info: " + ", ".join(missing),
                     "Ask tenant for access details before "
                     "scheduling in-unit work.")
            else:
                _pass(r, "MT008")

        leak_hits = find_phrases(t.description, LEAK_DAMAGE_PATTERNS)
        if leak_hits and t.photo_count == 0 and "MT013" not in rules:
            _add(r, "MT009",
                 f"leak/damage reported ({', '.join(leak_hits)}) "
                 "with no photos",
                 "Ask tenant for photos if safe to take; do not "
                 "delay emergency/urgent handling for photos.")
        elif leak_hits:
            _pass(r, "MT009", f"{t.photo_count} photo(s) attached")
        else:
            _skip(r, "MT009", "no leak/damage reported")

        if t.estimated_cost_usd is None:
            _skip(r, "MT010", "no estimate provided")
        elif t.estimated_cost_usd > state.policy.approval_threshold_usd:
            r.cost_approval_required = True
            _add(r, "MT010",
                 f"estimate ${t.estimated_cost_usd:,.0f} exceeds "
                 f"approval threshold "
                 f"${state.policy.approval_threshold_usd:,.0f}",
                 "Manager approval required before authorising "
                 "spend; agent authorises nothing.")
        else:
            _pass(r, "MT010",
                  f"estimate ${t.estimated_cost_usd:,.0f} within "
                  "threshold")

        r.decision = _decide(r)
        r.next_step = _DECISION_NEXT_STEP[r.decision]
        r.tenant_message_draft = _tenant_draft(r)
        r.work_order_draft = _work_order_draft(r)
        r.findings.sort(key=lambda f: f.rule_id)
        r.audit.sort(key=lambda a: a.rule_id)
    _transcript(state, "Coordinator",
                "decisions: " + ", ".join(
                    f"{r.ticket.ticket_id}={r.decision.value}"
                    for r in state.results)
                + ". All dispatch/spend items are recommendations "
                  "for human approval.")
    return state


ROLE_PIPELINE = [intake_checks, safety_screener, trade_classifier,
                 priority_scorer, history_checker, coordinator]
