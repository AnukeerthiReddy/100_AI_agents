"""Input loading and validation.

Malformed input fails loudly with ``ValueError`` — a lead batch that
cannot be parsed must never silently pass as clean. Unknown extra lead
fields are ignored except sensitive-attribute field names, which are
recorded by name only (values are dropped immediately, never stored).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .models import ICP, SENSITIVE_FIELDS, Lead, LeadResult, ResearchState


def load_dataset(path: str | Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"dataset is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise ValueError("dataset must be a JSON object")
    return data


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def _str_list(value, name: str) -> list[str]:
    _require(isinstance(value, list) and value
             and all(isinstance(v, str) and v.strip() for v in value),
             f"icp.{name} must be a non-empty list of strings")
    return [v.strip() for v in value]


def _parse_date(value, name: str) -> date:
    _require(isinstance(value, str), f"{name} must be an ISO date string")
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise ValueError(f"{name} is not a valid ISO date: {value!r}") from e


def _opt_str(value, name: str) -> str | None:
    if value is None:
        return None
    _require(isinstance(value, str), f"{name} must be a string or null")
    return value.strip() or None


def _opt_count(value, name: str) -> int | None:
    if value is None:
        return None
    _require(isinstance(value, int) and not isinstance(value, bool)
             and value >= 0, f"{name} must be a non-negative integer or null")
    return value


def parse_icp(raw: dict) -> ICP:
    icp = raw.get("icp")
    _require(isinstance(icp, dict), "dataset.icp must be an object")
    for key in ("target_industries", "employee_min", "employee_max",
                "regions", "tech_keywords", "target_titles"):
        _require(key in icp, f"icp.{key} is required")
    sensitive = sorted(set(icp) & SENSITIVE_FIELDS)
    _require(not sensitive,
             f"icp must not target sensitive attributes: {sensitive}")
    emp_min = _opt_count(icp["employee_min"], "icp.employee_min")
    emp_max = _opt_count(icp["employee_max"], "icp.employee_max")
    _require(emp_min is not None and emp_max is not None
             and emp_min <= emp_max,
             "icp employee band is inverted or missing")
    min_score = icp.get("min_score", 70)
    nurture = icp.get("nurture_score", 45)
    for name, val in (("min_score", min_score), ("nurture_score", nurture)):
        _require(isinstance(val, (int, float))
                 and not isinstance(val, bool) and 0 <= val <= 100,
                 f"icp.{name} must be a number in [0, 100]")
    _require(nurture <= min_score,
             "icp.nurture_score must be <= icp.min_score")
    max_age = icp.get("max_enrichment_age_days", 90)
    _require(isinstance(max_age, int) and not isinstance(max_age, bool)
             and max_age > 0,
             "icp.max_enrichment_age_days must be a positive integer")
    return ICP(
        target_industries=_str_list(icp["target_industries"],
                                    "target_industries"),
        employee_min=emp_min, employee_max=emp_max,
        regions=_str_list(icp["regions"], "regions"),
        tech_keywords=_str_list(icp["tech_keywords"], "tech_keywords"),
        target_titles=_str_list(icp["target_titles"], "target_titles"),
        min_score=float(min_score), nurture_score=float(nurture),
        max_enrichment_age_days=max_age)


def parse_lead(raw_lead, idx: int) -> Lead:
    _require(isinstance(raw_lead, dict), f"leads[{idx}] must be an object")
    lead_id = raw_lead.get("lead_id")
    company = raw_lead.get("company_name")
    _require(isinstance(lead_id, str) and lead_id.strip(),
             f"leads[{idx}].lead_id is required")
    _require(isinstance(company, str) and company.strip(),
             f"leads[{idx}].company_name is required")
    domain = _opt_str(raw_lead.get("company_domain"),
                      f"leads[{idx}].company_domain")
    return Lead(
        lead_id=lead_id.strip(), company_name=company.strip(),
        company_domain=domain.lower() if domain else None,
        contact_name=_opt_str(raw_lead.get("contact_name"),
                              f"leads[{idx}].contact_name") or "",
        contact_title=_opt_str(raw_lead.get("contact_title"),
                               f"leads[{idx}].contact_title") or "",
        email=(_opt_str(raw_lead.get("email"), f"leads[{idx}].email")
               or None),
        region=_opt_str(raw_lead.get("region"), f"leads[{idx}].region"),
        industry=_opt_str(raw_lead.get("industry"),
                          f"leads[{idx}].industry"),
        employee_count=_opt_count(raw_lead.get("employee_count"),
                                  f"leads[{idx}].employee_count"),
        consent_basis=_opt_str(raw_lead.get("consent_basis"),
                               f"leads[{idx}].consent_basis"),
        source=_opt_str(raw_lead.get("source"), f"leads[{idx}].source") or "",
        # Names only — values deliberately dropped here.
        sensitive_fields_present=sorted(set(raw_lead) & SENSITIVE_FIELDS),
    )


def parse_enrichment(raw: dict) -> dict:
    enrich = raw.get("enrichment", {})
    _require(isinstance(enrich, dict), "dataset.enrichment must be an object")
    out = {"company_registry": [], "tech_stack": [], "intent_signals": [],
           "suppression_list": []}
    for key in out:
        rows = enrich.get(key, [])
        _require(isinstance(rows, list),
                 f"enrichment.{key} must be a list")
        for i, row in enumerate(rows):
            _require(isinstance(row, dict),
                     f"enrichment.{key}[{i}] must be an object")
            row = dict(row)
            for date_key in ("updated_at", "observed_at"):
                if row.get(date_key) is not None:
                    row[date_key] = _parse_date(
                        row[date_key], f"enrichment.{key}[{i}].{date_key}")
            for num_key in ("confidence", "strength"):
                if row.get(num_key) is not None:
                    val = row[num_key]
                    _require(isinstance(val, (int, float))
                             and not isinstance(val, bool)
                             and 0 <= val <= 1,
                             f"enrichment.{key}[{i}].{num_key} must be "
                             "in [0, 1]")
            if key == "tech_stack":
                techs = row.get("technologies", [])
                _require(isinstance(techs, list)
                         and all(isinstance(t, str) for t in techs),
                         f"enrichment.tech_stack[{i}].technologies must "
                         "be a list of strings")
            if key == "company_registry" and \
                    row.get("employee_count") is not None:
                _opt_count(row["employee_count"],
                           f"enrichment.company_registry[{i}]"
                           ".employee_count")
            out[key].append(row)
    return out


def intake_node(state: ResearchState) -> ResearchState:
    """Node 1 — validate/parse the batch and flag duplicate leads."""
    raw = state.raw
    _require(isinstance(raw, dict), "dataset must be a JSON object")
    _require("as_of" in raw, "dataset.as_of is required (ISO date)")
    state.as_of = _parse_date(raw["as_of"], "dataset.as_of")
    state.icp = parse_icp(raw)
    leads_raw = raw.get("leads")
    _require(isinstance(leads_raw, list) and leads_raw,
             "dataset.leads must be a non-empty list")
    state.enrichment = parse_enrichment(raw)

    seen_ids: set[str] = set()
    seen_emails: dict[str, str] = {}
    seen_people: dict[tuple, str] = {}
    for idx, raw_lead in enumerate(leads_raw):
        lead = parse_lead(raw_lead, idx)
        _require(lead.lead_id not in seen_ids,
                 f"duplicate lead_id {lead.lead_id!r} in input")
        seen_ids.add(lead.lead_id)
        result = LeadResult(lead=lead)
        email_key = lead.email.strip().lower() if lead.email else None
        person_key = None
        if lead.company_domain and lead.contact_title:
            person_key = (lead.company_domain,
                          lead.contact_title.strip().lower(),
                          lead.contact_name.strip().lower())
        if email_key and email_key in seen_emails:
            result.add("LR001",
                       "Same email address as an earlier lead in the batch",
                       f"email matches {seen_emails[email_key]}")
        elif person_key and person_key in seen_people and lead.contact_name:
            result.add("LR001",
                       "Same company + contact title + contact as an "
                       "earlier lead",
                       f"matches {seen_people[person_key]}")
        if email_key:
            seen_emails.setdefault(email_key, lead.lead_id)
        if person_key:
            seen_people.setdefault(person_key, lead.lead_id)
        state.results.append(result)
    state.nodes_run.append("intake_dedupe")
    return state
