"""Practical OSCAL Assessment Results exchange for A²PEC cases."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from .engine import Evaluation
from .schema import AssuranceCase, Claim, EvidenceArtifact, ProofEvent


OSCAL_NAMESPACE = uuid.UUID("50ee0250-1d2e-4f75-9f99-3a8de4bcb201")


def _stable_uuid(case_id: str, value: str) -> str:
    return str(uuid.uuid5(OSCAL_NAMESPACE, f"{case_id}:{value}"))


def oscal_assessment_results(case: AssuranceCase, evaluation: Evaluation) -> str:
    observations = []
    risks = []
    for event in case.events:
        observation_uuid = _stable_uuid(case.case_id, f"event:{event.id}")
        relevant_evidence = [
            {
                "href": f"#{_stable_uuid(case.case_id, f'evidence:{evidence_id}')}",
                "description": f"A²PEC evidence {evidence_id}",
            }
            for evidence_id in event.evidence_ids
        ]
        observations.append(
            {
                "uuid": observation_uuid,
                "title": f"{event.id} - {event.kind}",
                "description": event.local_claim or event.premise,
                "methods": ["EXAMINE"],
                "types": ["finding" if event.kind in {"Rebut", "Undercut", "Undermine"} else "control-objective"],
                "collected": datetime.now(timezone.utc).isoformat(),
                "props": [
                    {"name": "a2pec-time", "value": event.time},
                    {"name": "a2pec-target", "value": evaluation.resolved_targets.get(event.id, event.target_id)},
                    {"name": "a2pec-actor", "value": event.actor},
                    {"name": "a2pec-warrant", "value": event.warrant},
                ],
                "relevant-evidence": relevant_evidence,
            }
        )
        if event.kind in {"Rebut", "Undercut", "Undermine"}:
            risks.append(
                {
                    "uuid": _stable_uuid(case.case_id, f"risk:{event.id}"),
                    "title": f"Defeater {event.id}",
                    "description": event.local_claim or event.premise,
                    "statement": f"{event.kind} affecting {evaluation.resolved_targets.get(event.id, event.target_id)}",
                    "status": "closed" if any(event.id in candidate.resolves for candidate in case.events) else "open",
                    "origins": [{"actors": [{"type": "party", "actor-uuid": _stable_uuid(case.case_id, f'actor:{event.actor}')}]}],
                    "related-observations": [{"observation-uuid": observation_uuid}],
                }
            )

    back_matter = {
        "resources": [
            {
                "uuid": _stable_uuid(case.case_id, f"evidence:{artifact.id}"),
                "title": artifact.title,
                "description": artifact.description,
                "rlinks": [{"href": artifact.uri}] if artifact.uri else [],
                "props": [
                    {"name": "a2pec-id", "value": artifact.id},
                    {"name": "sha256", "value": artifact.sha256},
                    {"name": "status", "value": artifact.status},
                ],
            }
            for artifact in case.evidence
        ]
    }
    payload = {
        "assessment-results": {
            "uuid": _stable_uuid(case.case_id, "assessment-results"),
            "metadata": {
                "title": f"A²PEC assessment results - {case.title}",
                "last-modified": datetime.now(timezone.utc).isoformat(),
                "version": "1.0",
                "oscal-version": "1.2.0",
                "props": [
                    {"name": "a2pec-case-id", "value": case.case_id},
                    {"name": "a2pec-top-claim", "value": case.top_claim},
                ],
            },
            "import-ap": {"href": "#a2pec-assessment-plan"},
            "results": [
                {
                    "uuid": _stable_uuid(case.case_id, "result"),
                    "title": case.title,
                    "description": case.description or case.top_claim,
                    "start": datetime.now(timezone.utc).isoformat(),
                    "reviewed-controls": {"control-selections": [{"include-all": {}}]},
                    "observations": observations,
                    "risks": risks,
                }
            ],
            "back-matter": back_matter,
        }
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def case_from_oscal(value: str | dict[str, Any]) -> AssuranceCase:
    data = json.loads(value) if isinstance(value, str) else value
    root = data.get("assessment-results", data)
    metadata = root.get("metadata", {})
    props = {item.get("name"): item.get("value", "") for item in metadata.get("props", [])}
    results = root.get("results", [])
    result = results[0] if results else {}
    title = result.get("title") or metadata.get("title") or "Imported OSCAL assessment"
    top_claim = props.get("a2pec-top-claim") or f"Assessment findings for {title} are adequately addressed."
    case = AssuranceCase(title=title, top_claim_id="C0", top_claim=top_claim, description=result.get("description", "Imported from OSCAL Assessment Results."))
    observations = result.get("observations", [])
    for index, observation in enumerate(observations, start=1):
        claim_id = f"C{index}"
        statement = observation.get("description") or observation.get("title") or f"OSCAL observation {index} is addressed."
        case.claims.append(Claim(claim_id, observation.get("title", f"Observation {index}"), statement, f"F{index}-oscalObservation", owner="Imported assessor"))
        props_map = {item.get("name"): item.get("value", "") for item in observation.get("props", [])}
        case.events.append(
            ProofEvent(
                id=f"e{index}",
                time=props_map.get("a2pec-time", "t1"),
                stage="OSCAL import",
                kind="Support",
                target_id=claim_id,
                actor=props_map.get("a2pec-actor", "OSCAL assessor"),
                premise=statement,
                local_claim=statement,
                warrant=props_map.get("a2pec-warrant", "Imported OSCAL observation supports this local claim."),
            )
        )
    resources = root.get("back-matter", {}).get("resources", [])
    for index, resource in enumerate(resources, start=1):
        resource_props = {item.get("name"): item.get("value", "") for item in resource.get("props", [])}
        rlinks = resource.get("rlinks", [])
        case.evidence.append(
            EvidenceArtifact(
                id=resource_props.get("a2pec-id") or f"EV{index}",
                title=resource.get("title", f"OSCAL resource {index}"),
                uri=rlinks[0].get("href", "") if rlinks else "",
                description=resource.get("description", ""),
                sha256=resource_props.get("sha256", ""),
                status=resource_props.get("status", "Current"),
            )
        )
    return case
