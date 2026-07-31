"""Serializable domain objects for an A2PEC assurance case."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
import uuid


@dataclass
class Claim:
    id: str
    title: str
    statement: str
    fluent: str
    critical: bool = True
    parent_id: str = "C0"
    node_type: str = "Claim"
    additional_parents: list[str] = field(default_factory=list)
    owner: str = ""
    workflow_status: str = "Draft"
    review_due: str = ""

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "Claim":
        return cls(
            id=str(value.get("id", "")).strip(),
            title=str(value.get("title", "")).strip(),
            statement=str(value.get("statement", "")).strip(),
            fluent=str(value.get("fluent", "")).strip(),
            critical=bool(value.get("critical", True)),
            parent_id=str(value.get("parent_id", "C0")).strip() or "C0",
            node_type=str(value.get("node_type", "Claim")).strip().title() or "Claim",
            additional_parents=[
                str(item).strip()
                for item in value.get("additional_parents", [])
                if str(item).strip()
            ],
            owner=str(value.get("owner", "")).strip(),
            workflow_status=str(value.get("workflow_status", "Draft")).strip().title() or "Draft",
            review_due=str(value.get("review_due", "")).strip(),
        )

    @property
    def parent_ids(self) -> list[str]:
        return list(dict.fromkeys([self.parent_id, *self.additional_parents]))


@dataclass
class EvidenceArtifact:
    id: str
    title: str
    kind: str = "Document"
    uri: str = ""
    description: str = ""
    sha256: str = ""
    owner: str = ""
    collected_at: str = ""
    expires_at: str = ""
    status: str = "Current"
    claim_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "EvidenceArtifact":
        return cls(
            id=str(value.get("id", "")).strip(),
            title=str(value.get("title", "")).strip(),
            kind=str(value.get("kind", "Document")).strip() or "Document",
            uri=str(value.get("uri", "")).strip(),
            description=str(value.get("description", "")).strip(),
            sha256=str(value.get("sha256", "")).strip(),
            owner=str(value.get("owner", "")).strip(),
            collected_at=str(value.get("collected_at", "")).strip(),
            expires_at=str(value.get("expires_at", "")).strip(),
            status=str(value.get("status", "Current")).strip().title() or "Current",
            claim_ids=[str(item).strip() for item in value.get("claim_ids", []) if str(item).strip()],
        )


@dataclass
class ProofEvent:
    id: str
    time: str
    stage: str
    kind: str
    target_id: str
    target_kind: str = "claim"
    actor: str = "Assurance actor"
    premise: str = ""
    local_claim: str = ""
    warrant: str = ""
    uncertainty: str = "None"
    evidence_ids: list[str] = field(default_factory=list)
    resolves: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ProofEvent":
        return cls(
            id=str(value.get("id", "")).strip(),
            time=str(value.get("time", "t1")).strip() or "t1",
            stage=str(value.get("stage", "Assurance update")).strip() or "Assurance update",
            kind=str(value.get("kind", "Support")).strip().title() or "Support",
            target_id=str(value.get("target_id", "")).strip(),
            target_kind=str(value.get("target_kind", "claim")).strip().lower() or "claim",
            actor=str(value.get("actor", "Assurance actor")).strip() or "Assurance actor",
            premise=str(value.get("premise", "")).strip(),
            local_claim=str(value.get("local_claim", "")).strip(),
            warrant=str(value.get("warrant", "")).strip(),
            uncertainty=str(value.get("uncertainty", "None")).strip().title() or "None",
            evidence_ids=[str(item).strip() for item in value.get("evidence_ids", []) if str(item).strip()],
            resolves=[str(item).strip() for item in value.get("resolves", []) if str(item).strip()],
        )


@dataclass
class ReviewDecision:
    id: str
    target_id: str
    target_kind: str
    reviewer: str
    decision: str
    comment: str = ""
    created_at: str = ""
    due_at: str = ""

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ReviewDecision":
        return cls(
            id=str(value.get("id", "")).strip(),
            target_id=str(value.get("target_id", "")).strip(),
            target_kind=str(value.get("target_kind", "claim")).strip().lower() or "claim",
            reviewer=str(value.get("reviewer", "")).strip(),
            decision=str(value.get("decision", "In Review")).strip().title() or "In Review",
            comment=str(value.get("comment", "")).strip(),
            created_at=str(value.get("created_at", "")).strip(),
            due_at=str(value.get("due_at", "")).strip(),
        )


@dataclass
class AssuranceCase:
    title: str
    top_claim_id: str
    top_claim: str
    claims: list[Claim] = field(default_factory=list)
    events: list[ProofEvent] = field(default_factory=list)
    description: str = ""
    evidence: list[EvidenceArtifact] = field(default_factory=list)
    case_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    reviews: list[ReviewDecision] = field(default_factory=list)
    require_approval: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "a2pec-assurance-case/1.0",
            **asdict(self),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "AssuranceCase":
        return cls(
            title=str(value.get("title", "Untitled assurance case")).strip(),
            top_claim_id=str(value.get("top_claim_id", "C0")).strip() or "C0",
            top_claim=str(value.get("top_claim", "")).strip(),
            claims=[Claim.from_dict(item) for item in value.get("claims", [])],
            events=[ProofEvent.from_dict(item) for item in value.get("events", [])],
            description=str(value.get("description", "")).strip(),
            evidence=[EvidenceArtifact.from_dict(item) for item in value.get("evidence", [])],
            case_id=str(value.get("case_id", "")).strip() or uuid.uuid4().hex[:12],
            reviews=[ReviewDecision.from_dict(item) for item in value.get("reviews", [])],
            require_approval=bool(value.get("require_approval", True)),
        )
