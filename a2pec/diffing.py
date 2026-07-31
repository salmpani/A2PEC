"""Structural and assurance-state comparison between case baselines."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .engine import evaluate_case
from .schema import AssuranceCase


@dataclass
class CaseDiff:
    added_claims: list[str]
    removed_claims: list[str]
    modified_claims: list[str]
    added_events: list[str]
    removed_events: list[str]
    modified_events: list[str]
    added_evidence: list[str]
    removed_evidence: list[str]
    modified_evidence: list[str]
    state_changes: list[dict[str, str]]
    affected_paths: list[str]

    @property
    def change_count(self) -> int:
        return sum(
            len(value)
            for value in (
                self.added_claims,
                self.removed_claims,
                self.modified_claims,
                self.added_events,
                self.removed_events,
                self.modified_events,
                self.added_evidence,
                self.removed_evidence,
                self.modified_evidence,
                self.state_changes,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compare_collections(before: list[Any], after: list[Any]) -> tuple[list[str], list[str], list[str]]:
    before_map = {item.id: asdict(item) for item in before}
    after_map = {item.id: asdict(item) for item in after}
    added = sorted(set(after_map) - set(before_map))
    removed = sorted(set(before_map) - set(after_map))
    modified = sorted(
        item_id
        for item_id in set(before_map) & set(after_map)
        if before_map[item_id] != after_map[item_id]
    )
    return added, removed, modified


def compare_cases(before: AssuranceCase, after: AssuranceCase) -> CaseDiff:
    added_claims, removed_claims, modified_claims = _compare_collections(before.claims, after.claims)
    added_events, removed_events, modified_events = _compare_collections(before.events, after.events)
    added_evidence, removed_evidence, modified_evidence = _compare_collections(before.evidence, after.evidence)

    before_eval = evaluate_case(before)
    after_eval = evaluate_case(after)
    before_final = before_eval.claim_snapshots[-1] if before_eval.claim_snapshots else {}
    after_final = after_eval.claim_snapshots[-1] if after_eval.claim_snapshots else {}
    state_changes: list[dict[str, str]] = []
    for claim_id in sorted(set(before_final) | set(after_final)):
        previous = before_final.get(claim_id, {}).get("status", "absent")
        current = after_final.get(claim_id, {}).get("status", "absent")
        if previous != current:
            state_changes.append({"claim": claim_id, "before": previous, "after": current})

    changed_nodes = set(
        added_claims + removed_claims + modified_claims
        + [
            after_eval.resolved_targets.get(event_id, before_eval.resolved_targets.get(event_id, event_id))
            for event_id in added_events + removed_events + modified_events
        ]
    )
    affected_paths = sorted(
        f"{node_id} -> {after.top_claim_id}"
        for node_id in changed_nodes
        if node_id and node_id != after.top_claim_id
    )
    return CaseDiff(
        added_claims,
        removed_claims,
        modified_claims,
        added_events,
        removed_events,
        modified_events,
        added_evidence,
        removed_evidence,
        modified_evidence,
        state_changes,
        affected_paths,
    )
