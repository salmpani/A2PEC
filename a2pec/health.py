"""Assurance-case quality and completeness diagnostics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from .engine import Evaluation
from .schema import AssuranceCase


@dataclass
class HealthIssue:
    severity: str
    code: str
    node_id: str
    message: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HealthReport:
    score: int
    issues: list[HealthIssue]

    @property
    def critical_count(self) -> int:
        return sum(issue.severity == "critical" for issue in self.issues)

    @property
    def warning_count(self) -> int:
        return sum(issue.severity == "warning" for issue in self.issues)

    @property
    def info_count(self) -> int:
        return sum(issue.severity == "info" for issue in self.issues)


def assess_case_health(
    case: AssuranceCase,
    evaluation: Evaluation,
    *,
    today: date | None = None,
) -> HealthReport:
    today = today or date.today()
    issues: list[HealthIssue] = []
    claim_ids = {claim.id for claim in case.claims}
    evidence_ids = {item.id for item in case.evidence}
    support_by_claim = {claim.id: [] for claim in case.claims}
    accepted_targets = {
        review.target_id
        for review in case.reviews
        if review.decision.lower() == "accepted"
    }

    for event in case.events:
        target = evaluation.resolved_targets.get(event.id, "")
        if event.kind in {"Support", "Mitigation", "Validation"} and target in support_by_claim:
            support_by_claim[target].append(event.id)
        if not event.premise:
            issues.append(HealthIssue("warning", "MISSING_PREMISE", event.id, "Proof-event has no premise or evidence statement.", "Record the observation, artifact, or assumption used by the event."))
        if not event.warrant:
            issues.append(HealthIssue("warning", "MISSING_WARRANT", event.id, "Proof-event has no warrant.", "Explain why the premise supports or challenges the local claim."))
        for evidence_id in event.evidence_ids:
            if evidence_id not in evidence_ids:
                issues.append(HealthIssue("critical", "BROKEN_EVIDENCE_REFERENCE", event.id, f"References unknown evidence {evidence_id}.", "Register the artifact or remove the broken reference."))
        for attack_id in event.resolves:
            if attack_id not in {candidate.id for candidate in case.events}:
                issues.append(HealthIssue("critical", "BROKEN_RESOLUTION", event.id, f"Attempts to resolve unknown event {attack_id}.", "Select an existing defeater event."))

    for claim in case.claims:
        for parent_id in claim.parent_ids:
            if parent_id != case.top_claim_id and parent_id not in claim_ids:
                issues.append(HealthIssue("critical", "ORPHAN_CLAIM", claim.id, f"Parent node {parent_id} does not exist.", "Attach the node to an existing parent."))
        if not support_by_claim.get(claim.id):
            severity = "critical" if claim.critical else "warning"
            issues.append(HealthIssue(severity, "UNSUPPORTED_CLAIM", claim.id, "Claim has no supporting, mitigating, or validating proof-event.", "Add a proof-event with a premise and warrant."))
        if not claim.owner:
            issues.append(HealthIssue("warning", "UNOWNED_NODE", claim.id, "Node has no accountable owner.", "Assign an assurance owner."))
        if claim.workflow_status.lower() in {"draft", "in review", "rejected"}:
            severity = "critical" if claim.critical and claim.workflow_status.lower() == "rejected" else "warning"
            issues.append(HealthIssue(severity, "REVIEW_STATUS", claim.id, f"Workflow status is {claim.workflow_status}.", "Complete review and record an approval decision."))
        if claim.review_due:
            try:
                due = date.fromisoformat(claim.review_due)
                if due < today and claim.workflow_status.lower() != "accepted":
                    issues.append(HealthIssue("critical", "OVERDUE_REVIEW", claim.id, f"Review was due on {claim.review_due}.", "Assign a reviewer and complete the decision."))
            except ValueError:
                issues.append(HealthIssue("warning", "INVALID_REVIEW_DUE", claim.id, "Review due date is not an ISO date.", "Use YYYY-MM-DD."))

    parent_graph = {
        claim.id: [parent for parent in claim.parent_ids if parent in claim_ids]
        for claim in case.claims
    }
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> bool:
        if node_id in visiting:
            return True
        if node_id in visited:
            return False
        visiting.add(node_id)
        cyclic = any(visit(parent_id) for parent_id in parent_graph.get(node_id, []))
        visiting.remove(node_id)
        visited.add(node_id)
        return cyclic

    for claim_id in parent_graph:
        if visit(claim_id):
            issues.append(HealthIssue("critical", "CYCLIC_HIERARCHY", claim_id, "The assurance hierarchy contains a dependency cycle.", "Remove or redirect a parent relationship to restore an acyclic argument structure."))

    if case.require_approval and case.top_claim_id not in accepted_targets:
        issues.append(HealthIssue("critical", "TOP_CLAIM_UNAPPROVED", case.top_claim_id, "The case requires approval but the top claim has no accepted review decision.", "Record independent acceptance before operational use."))

    for claim_id, attack_ids in evaluation.unresolved_attacks.items():
        claim = next((item for item in case.claims if item.id == claim_id), None)
        severity = "critical" if claim and claim.critical else "warning"
        issues.append(HealthIssue(severity, "UNRESOLVED_DEFEATER", claim_id, f"Open defeaters: {', '.join(attack_ids)}.", "Add mitigation or validation that explicitly resolves each defeater."))

    used_evidence = {item for event in case.events for item in event.evidence_ids}
    for artifact in case.evidence:
        if not artifact.sha256:
            issues.append(HealthIssue("warning", "UNHASHED_EVIDENCE", artifact.id, "Evidence has no integrity hash.", "Record a SHA-256 digest or upload the artifact through the registry."))
        if not artifact.owner:
            issues.append(HealthIssue("warning", "OWNERLESS_EVIDENCE", artifact.id, "Evidence has no accountable owner.", "Assign an evidence custodian."))
        if artifact.id not in used_evidence:
            issues.append(HealthIssue("info", "UNUSED_EVIDENCE", artifact.id, "Evidence is registered but not cited by a proof-event.", "Link it to the event that interprets the artifact."))
        if artifact.status.lower() in {"revoked", "superseded", "invalid"}:
            issues.append(HealthIssue("critical", "INVALID_EVIDENCE", artifact.id, f"Evidence status is {artifact.status}.", "Replace or revalidate the artifact and reassess affected claims."))
        if artifact.expires_at:
            try:
                expiry = date.fromisoformat(artifact.expires_at)
                if expiry < today:
                    issues.append(HealthIssue("critical", "EXPIRED_EVIDENCE", artifact.id, f"Evidence expired on {artifact.expires_at}.", "Collect fresh evidence and revalidate linked claims."))
                elif (expiry - today).days <= 30:
                    issues.append(HealthIssue("warning", "EXPIRING_EVIDENCE", artifact.id, f"Evidence expires on {artifact.expires_at}.", "Schedule evidence renewal before expiry."))
            except ValueError:
                issues.append(HealthIssue("warning", "INVALID_EXPIRY", artifact.id, "Evidence expiry is not an ISO date.", "Use YYYY-MM-DD."))

    for warning in evaluation.warnings:
        issues.append(HealthIssue("warning", "MODEL_VALIDATION", case.case_id, warning, "Correct the model field identified by the validator."))

    deduction = sum(
        {"critical": 15, "warning": 5, "info": 1}.get(issue.severity, 0)
        for issue in issues
    )
    return HealthReport(score=max(0, 100 - deduction), issues=issues)
