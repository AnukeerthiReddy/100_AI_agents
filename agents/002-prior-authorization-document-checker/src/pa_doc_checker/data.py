"""Load + validate a synthetic prior-authorization packet batch (JSON).

Schema (all data synthetic; patient/member IDs are pseudonyms)::

    {
      "as_of": "2026-12-14",
      "payer_checklists": {                      # optional, keyed by payer_id
        "PAYER-EXAMPLE": {
          "required_documents": [
            {"doc_type": "clinical_notes", "max_age_days": 90,
             "requires_signature": true}
          ],
          "required_justification_elements": ["failed_conservative_therapy"],
          "covered_procedure_codes": ["72148"]
        }
      },
      "packets": [
        {
          "packet_id": "PA-001",
          "patient_id": "PT-SYN-001",            # pseudonym only
          "payer_id": "PAYER-EXAMPLE",
          "member_id": "MBR-SYN-001",
          "procedure_code": "72148",             # CPT or HCPCS
          "diagnosis_codes": ["M54.50"],         # ICD-10
          "provider": {"name": "...", "npi": "1234567893"},
          "submission_deadline": "2026-12-21",
          "payer_requirements": {...},           # optional per-packet override
          "justification_elements_present": ["failed_conservative_therapy"],
          "note_excerpt": "synthetic text only",
          "documents": [
            {"doc_id": "DOC-1", "doc_type": "clinical_notes",
             "document_date": "2026-12-01", "patient_id": "PT-SYN-001",
             "signed": true, "expires_on": null, "content_hash": "abc"}
          ]
        }
      ]
    }

Malformed input raises ValueError loudly — a checker that silently passes
a packet it could not parse is worse than no checker.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .models import (CrewState, Document, Packet, PacketResult,
                     PayerRequirements, RequiredDocument)


def load_dataset(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _date(value, field_name: str, *, required: bool = False) -> date | None:
    if value in (None, ""):
        if required:
            raise ValueError(f"missing required date field: {field_name}")
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as e:
        raise ValueError(f"invalid date in {field_name}: {value!r}") from e


def _requirements(raw: dict, payer_id: str) -> PayerRequirements:
    if not isinstance(raw, dict):
        raise ValueError(f"payer requirements for {payer_id!r} must be an object")
    docs = []
    for d in raw.get("required_documents", []):
        if not d.get("doc_type"):
            raise ValueError("required_documents entry missing doc_type")
        docs.append(RequiredDocument(
            doc_type=str(d["doc_type"]),
            max_age_days=d.get("max_age_days"),
            requires_signature=bool(d.get("requires_signature", False)),
        ))
    return PayerRequirements(
        payer_id=str(raw.get("payer_id", payer_id)),
        required_documents=docs,
        required_justification_elements=list(
            raw.get("required_justification_elements", [])),
        covered_procedure_codes=[str(c) for c in
                                 raw.get("covered_procedure_codes", [])],
    )


def parse_dataset(raw: dict) -> CrewState:
    if not isinstance(raw, dict) or "packets" not in raw:
        raise ValueError("dataset must be an object with a 'packets' list")
    as_of = _date(raw.get("as_of"), "as_of", required=True)
    checklists = {pid: _requirements(c, pid)
                  for pid, c in raw.get("payer_checklists", {}).items()}

    packets: list[Packet] = []
    seen_ids: set[str] = set()
    for i, p in enumerate(raw["packets"]):
        for key in ("packet_id", "patient_id", "payer_id"):
            if not p.get(key):
                raise ValueError(f"packets[{i}] missing {key}")
        if p["packet_id"] in seen_ids:
            raise ValueError(f"duplicate packet_id: {p['packet_id']}")
        seen_ids.add(p["packet_id"])

        # Per-packet checklist wins; else the payer checklist; else None
        # (PA016 escalates — never guess a payer's requirements).
        if p.get("payer_requirements") is not None:
            requirements = _requirements(p["payer_requirements"], p["payer_id"])
        else:
            requirements = checklists.get(p["payer_id"])

        provider = p.get("provider", {}) or {}
        documents = []
        for j, d in enumerate(p.get("documents", [])):
            for key in ("doc_id", "doc_type", "document_date"):
                if not d.get(key):
                    raise ValueError(
                        f"packets[{i}].documents[{j}] missing {key}")
            documents.append(Document(
                doc_id=str(d["doc_id"]),
                doc_type=str(d["doc_type"]),
                document_date=_date(d["document_date"], "document_date",
                                    required=True),
                patient_id=str(d.get("patient_id", "")),
                signed=bool(d.get("signed", False)),
                expires_on=_date(d.get("expires_on"), "expires_on"),
                content_hash=str(d.get("content_hash", "")),
            ))

        packets.append(Packet(
            packet_id=str(p["packet_id"]),
            patient_id=str(p["patient_id"]),
            payer_id=str(p["payer_id"]),
            member_id=str(p.get("member_id", "")),
            procedure_code=str(p.get("procedure_code", "")).strip().upper(),
            diagnosis_codes=[str(c).strip().upper()
                             for c in p.get("diagnosis_codes", [])],
            provider_name=str(provider.get("name", "")),
            provider_npi=str(provider.get("npi", "")).strip(),
            submission_deadline=_date(p.get("submission_deadline"),
                                      "submission_deadline"),
            documents=documents,
            justification_elements_present=list(
                p.get("justification_elements_present", [])),
            note_excerpt=str(p.get("note_excerpt", "")),
            requirements=requirements,
        ))

    state = CrewState(as_of=as_of, packets=packets)
    state.results = [PacketResult(packet=p) for p in packets]
    return state
