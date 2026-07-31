"""Optional REST and webhook service for continuous A²PEC ingestion."""

from __future__ import annotations

import os
import re
from typing import Any

from fastapi import Body, FastAPI, Header, HTTPException

from a2pec.integrations import normalize_webhook
from a2pec.repository import CaseRepository
from a2pec.schema import AssuranceCase, ProofEvent


app = FastAPI(title="A²PEC Assurance API", version="1.0.0")
repository = CaseRepository()


def _authorize(authorization: str | None) -> None:
    expected = os.getenv("A2PEC_API_TOKEN", "").strip()
    if expected and authorization != f"Bearer {expected}":
        raise HTTPException(status_code=401, detail="Invalid or missing bearer token.")


def _next_event_id(case: AssuranceCase) -> str:
    numbers = []
    for event in case.events:
        match = re.search(r"\d+", event.id)
        if match:
            numbers.append(int(match.group()))
    return f"e{max(numbers, default=0) + 1}"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "A²PEC Assurance API"}


@app.get("/cases")
def list_cases(authorization: str | None = Header(default=None)) -> list[dict[str, Any]]:
    _authorize(authorization)
    return repository.list_cases()


@app.post("/cases")
def save_case(payload: dict[str, Any] = Body(...), authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(authorization)
    case = AssuranceCase.from_dict(payload)
    version = repository.save_version(case, "REST API", "Case submitted through API")
    return {"case_id": case.case_id, "version": version}


@app.get("/cases/{case_id}")
def get_case(case_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(authorization)
    case = repository.load_version(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    return case.to_dict()


@app.post("/cases/{case_id}/events")
def append_event(case_id: str, payload: dict[str, Any] = Body(...), authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(authorization)
    case = repository.load_version(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    event = ProofEvent.from_dict(payload)
    if any(existing.id == event.id for existing in case.events):
        raise HTTPException(status_code=409, detail=f"Event {event.id} already exists.")
    case.events.append(event)
    version = repository.save_version(case, "REST API", f"Appended event {event.id}")
    return {"case_id": case_id, "version": version, "event_id": event.id}


@app.post("/webhooks/{source}/{case_id}")
def ingest_webhook(
    source: str,
    case_id: str,
    target_claim: str,
    time: str,
    payload: dict[str, Any] = Body(...),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(authorization)
    case = repository.load_version(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    if target_claim not in {case.top_claim_id, *(claim.id for claim in case.claims)}:
        raise HTTPException(status_code=400, detail="Unknown target claim.")
    event = normalize_webhook(
        source,
        payload,
        event_id=_next_event_id(case),
        target_claim=target_claim,
        time=time,
        stage=f"{source.title()} webhook",
    )
    case.events.append(event)
    version = repository.save_version(case, source.title(), f"Ingested {source} webhook")
    return {"case_id": case_id, "version": version, "event": event.to_dict() if hasattr(event, "to_dict") else event.__dict__}
