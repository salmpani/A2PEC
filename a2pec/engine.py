"""Localized temporal evaluation for A2PEC assurance cases."""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from .schema import AssuranceCase, Claim, ProofEvent


ACTIVE = "active"
CLIPPED = "clipped"
UNDECIDED = "undecided"

SUPPORTED_KINDS = {"Support", "Undercut", "Undermine", "Rebut", "Mitigation", "Validation"}


@dataclass
class Stage:
    time: str
    label: str


@dataclass
class Evaluation:
    stages: list[Stage]
    claim_snapshots: list[dict[str, dict[str, Any]]]
    top_snapshots: list[dict[str, Any]]
    sequences: dict[str, list[dict[str, Any]]]
    resolved_targets: dict[str, str]
    unresolved_attacks: dict[str, list[str]]
    warnings: list[str]

    def snapshot_at(self, index: int) -> dict[str, dict[str, Any]]:
        return self.claim_snapshots[index]


def time_key(value: str) -> tuple[int, str]:
    match = re.search(r"\d+", value)
    return (int(match.group()) if match else 10_000, value.casefold())


def _claim_lookup(case: AssuranceCase) -> dict[str, Claim]:
    return {claim.id: claim for claim in case.claims}


def _resolve_target(
    case: AssuranceCase,
    event: ProofEvent,
    event_lookup: dict[str, ProofEvent],
) -> str:
    if event.target_kind == "claim":
        return event.target_id
    target_event = event_lookup.get(event.target_id)
    if target_event is None:
        return ""
    return _resolve_target(case, target_event, event_lookup)


def validate_case(case: AssuranceCase) -> list[str]:
    warnings: list[str] = []
    claim_ids = [claim.id for claim in case.claims]
    event_ids = [event.id for event in case.events]
    for claim_id in sorted(set(claim_ids)):
        if claim_ids.count(claim_id) > 1:
            warnings.append(f"Duplicate claim ID: {claim_id}.")
    for event_id in sorted(set(event_ids)):
        if event_ids.count(event_id) > 1:
            warnings.append(f"Duplicate proof-event ID: {event_id}.")
    if not case.top_claim.strip():
        warnings.append("The top-level assurance claim is empty.")
    for claim in case.claims:
        if not claim.id:
            warnings.append("A subclaim has no ID.")
        if not claim.statement:
            warnings.append(f"{claim.id or 'A subclaim'} has no statement.")
        if not claim.fluent:
            warnings.append(f"{claim.id or 'A subclaim'} has no fluent.")
    for event in case.events:
        if event.kind not in SUPPORTED_KINDS:
            warnings.append(f"{event.id} uses unsupported event type {event.kind}.")
        if event.target_kind == "claim":
            valid = event.target_id == case.top_claim_id or event.target_id in claim_ids
        else:
            valid = event.target_id in event_ids
        if not valid:
            warnings.append(f"{event.id} has an unresolved {event.target_kind} target: {event.target_id}.")
    return list(dict.fromkeys(warnings))


def _transition(previous: dict[str, Any], event: ProofEvent) -> tuple[str, str]:
    if event.kind == "Support":
        predicate = "ActiveAt" if previous["ever_active"] else "Initiates"
        return ACTIVE, predicate
    if event.kind in {"Undercut", "Undermine"}:
        return CLIPPED, "Clipped"
    if event.kind == "Rebut":
        return UNDECIDED, "Terminates"
    if event.kind in {"Mitigation", "Validation"}:
        return ACTIVE, "ReValidated"
    return UNDECIDED, "Undecided"


def _derive_branch_state(state: dict[str, Any], preferred_predicate: str = "") -> tuple[str, str]:
    active_attack_kinds = list(state["active_attacks"].values())
    if "Rebut" in active_attack_kinds:
        return UNDECIDED, "Terminates"
    if active_attack_kinds:
        return CLIPPED, "Clipped"
    if state["has_support"]:
        return ACTIVE, preferred_predicate or ("ActiveAt" if state["ever_active"] else "Initiates")
    return UNDECIDED, "Undecided"


def evaluate_case(case: AssuranceCase) -> Evaluation:
    """Apply proof-events in time order and return all fluent snapshots.

    The user-facing state space is intentionally compact:

    - Active: the claim currently has effective support or has been revalidated.
    - Clipped: an undercut or undermine locally suspends its assurance fluent.
    - Undecided: no effective support exists, or a rebuttal terminated the claim.
    """

    warnings = validate_case(case)
    claims = _claim_lookup(case)
    event_lookup = {event.id: event for event in case.events}
    resolved_targets = {
        event.id: _resolve_target(case, event, event_lookup)
        for event in case.events
    }

    labels: dict[str, str] = {}
    for event in case.events:
        labels.setdefault(event.time, event.stage)
    stages = [Stage(time, labels[time]) for time in sorted(labels, key=time_key)]
    if not stages:
        stages = [Stage("t1", "Initial assurance state")]

    states = {
        claim.id: {
            "status": UNDECIDED,
            "predicate": "Undecided",
            "last_event": "",
            "stage_events": [],
            "ever_active": False,
            "has_support": False,
            "active_attacks": {},
            "resolved_attacks": [],
        }
        for claim in case.claims
    }
    sequences: dict[str, list[dict[str, Any]]] = {claim.id: [] for claim in case.claims}
    claim_snapshots: list[dict[str, dict[str, Any]]] = []
    top_snapshots: list[dict[str, Any]] = []

    for stage in stages:
        for state in states.values():
            state["stage_events"] = []
            if state["status"] == ACTIVE:
                state["predicate"] = "ActiveAt"
        top_events: list[ProofEvent] = []

        for event in [item for item in case.events if item.time == stage.time]:
            target = resolved_targets.get(event.id, "")
            if target == case.top_claim_id:
                top_events.append(event)
                continue
            if target not in claims:
                continue
            state = states[target]
            preferred_predicate = ""
            if event.kind == "Support":
                state["has_support"] = True
                preferred_predicate = "ActiveAt" if state["ever_active"] else "Initiates"
            elif event.kind in {"Undercut", "Undermine", "Rebut"}:
                state["active_attacks"][event.id] = event.kind
            elif event.kind in {"Mitigation", "Validation"}:
                resolved_here = [
                    attack_id for attack_id in event.resolves
                    if attack_id in state["active_attacks"]
                ]
                for attack_id in resolved_here:
                    state["active_attacks"].pop(attack_id, None)
                state["resolved_attacks"].extend(
                    attack_id for attack_id in resolved_here
                    if attack_id not in state["resolved_attacks"]
                )
                state["has_support"] = True
                if resolved_here or not state["active_attacks"]:
                    preferred_predicate = "ReValidated"

            status, predicate = _derive_branch_state(state, preferred_predicate)
            states[target].update(
                {
                    "status": status,
                    "predicate": predicate,
                    "last_event": event.id,
                    "ever_active": states[target]["ever_active"] or status == ACTIVE,
                }
            )
            states[target]["stage_events"].append(event)
            sequences[target].append(
                {
                    "time": stage.time,
                    "event_id": event.id,
                    "event_type": event.kind,
                    "predicate": predicate,
                    "status": status,
                    "resolves": list(event.resolves),
                    "open_attacks": list(state["active_attacks"]),
                }
            )

        snapshot = deepcopy(states)
        claim_snapshots.append(snapshot)

        critical_ids = [claim.id for claim in case.claims if claim.critical]
        derived_ids = critical_ids or list(claims)
        statuses = [states[claim_id]["status"] for claim_id in derived_ids]
        if statuses and all(status == ACTIVE for status in statuses):
            top_status, top_predicate = ACTIVE, "ActiveAt"
        elif any(status == CLIPPED for status in statuses):
            top_status, top_predicate = CLIPPED, "Clipped"
        else:
            top_status, top_predicate = UNDECIDED, "Undecided"

        for event in top_events:
            if event.kind in {"Undercut", "Undermine"}:
                top_status, top_predicate = CLIPPED, "Clipped"
            elif event.kind == "Rebut":
                top_status, top_predicate = UNDECIDED, "Terminates"
            elif event.kind in {"Support", "Mitigation", "Validation"} and statuses and all(
                status == ACTIVE for status in statuses
            ):
                top_status = ACTIVE
                top_predicate = "ReValidated" if event.kind in {"Mitigation", "Validation"} else "ActiveAt"

        top_snapshots.append(
            {
                "status": top_status,
                "predicate": top_predicate,
                "events": top_events,
                "active": sum(status == ACTIVE for status in statuses),
                "clipped": sum(status == CLIPPED for status in statuses),
                "undecided": sum(status == UNDECIDED for status in statuses),
            }
        )

    return Evaluation(
        stages=stages,
        claim_snapshots=claim_snapshots,
        top_snapshots=top_snapshots,
        sequences=sequences,
        resolved_targets=resolved_targets,
        unresolved_attacks={
            claim_id: list(state["active_attacks"])
            for claim_id, state in states.items()
            if state["active_attacks"]
        },
        warnings=warnings,
    )
