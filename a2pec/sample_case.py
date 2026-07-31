"""The autonomous-drone assurance story from the A2PEC paper."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from .schema import AssuranceCase, Claim, EvidenceArtifact, ProofEvent, ReviewDecision


def _event(
    event_id: str,
    time: str,
    stage: str,
    kind: str,
    target_id: str,
    actor: str,
    premise: str,
    local_claim: str,
    warrant: str,
    *,
    target_kind: str = "claim",
    uncertainty: str = "None",
    evidence_ids: list[str] | None = None,
    resolves: list[str] | None = None,
) -> ProofEvent:
    return ProofEvent(
        id=event_id,
        time=time,
        stage=stage,
        kind=kind,
        target_id=target_id,
        target_kind=target_kind,
        actor=actor,
        premise=premise,
        local_claim=local_claim,
        warrant=warrant,
        uncertainty=uncertainty,
        evidence_ids=evidence_ids or [],
        resolves=resolves or [],
    )


UAV_CASE = AssuranceCase(
    title="AI-enabled UAV detect-and-avoid assurance",
    description="A five-stage A²PEC story spanning initial validation, cyber-AI anomalies, review, mitigation, and monitoring.",
    top_claim_id="C0",
    top_claim="The autonomous drone is acceptably safe for detect-and-avoid missions within its approved ODD.",
    claims=[
        Claim("C1", "AI perception validity", "AI perception detects relevant obstacles with sufficient validity inside the approved ODD.", "F1-perceptionValidity", parent_id="C0", owner="AI Assurance Team", workflow_status="Accepted"),
        Claim("C2", "Runtime monitoring", "The runtime monitor detects low-confidence, OOD, anomalous, or suspicious conditions.", "F2-runtimeMonitorCoverage", parent_id="C0", owner="Runtime Assurance Team", workflow_status="Accepted"),
        Claim("C3", "Fallback safety", "The fallback controller reaches a safe state when AI or cyber assumptions become unreliable.", "F3-fallbackReadiness", parent_id="C0", owner="Flight Safety Team", workflow_status="Accepted"),
        Claim("C4", "Cyber integrity", "The deployed model and software match the validated baseline and remain integrity protected.", "F4-cyberIntegrity", parent_id="C0", owner="Cybersecurity Team", workflow_status="Accepted"),
        Claim("C5", "Evidence traceability", "Operational logs and evidence remain trustworthy and usable for assurance-case updates.", "F5-evidenceTraceability", parent_id="C0", owner="Evidence Custodian", workflow_status="Accepted"),
    ],
    evidence=[
        EvidenceArtifact("EV1", "Approved perception validation report", "Test report", "repository://validation/perception-v3", "Obstacle and ODD validation results.", "sha256-demo-perception", "AI Assurance Team", "2026-01-15", "2027-01-15", "Current", ["C1"]),
        EvidenceArtifact("EV2", "Runtime monitor verification report", "Test report", "repository://verification/runtime-monitor", "Coverage for confidence, OOD, and anomaly detection.", "sha256-demo-monitor", "Runtime Assurance Team", "2026-01-18", "2027-01-18", "Current", ["C2"]),
        EvidenceArtifact("EV3", "Fallback controller test evidence", "Test report", "repository://verification/fallback", "Hover, slowdown, and return-to-home verification.", "sha256-demo-fallback", "Flight Test Team", "2026-01-20", "2027-01-20", "Current", ["C3"]),
        EvidenceArtifact("EV4", "Model integrity attestation", "Attestation", "repository://integrity/model-baseline", "Secure boot and model checksum attestation.", "sha256-demo-integrity", "Cybersecurity Team", "2026-01-22", "2027-01-22", "Current", ["C4"]),
        EvidenceArtifact("EV5", "Signed assurance log bundle", "Runtime log", "repository://operations/signed-logs", "Signed operational evidence and repository links.", "sha256-demo-logs", "Evidence Custodian", "2026-01-25", "2027-01-25", "Current", ["C5"]),
    ],
    events=[
        _event("e1", "t1", "Initial validation", "Support", "C3", "Safety Engineer", "Hazard analysis allocates a detect-and-avoid safety requirement.", "Fallback behavior is required by the safety architecture.", "Allocated hazards must be controlled by verified mitigations."),
        _event("e2", "t1", "Initial validation", "Support", "C1", "AI Assurance Engineer", "The model passed approved obstacle and ODD validation data.", "Perception is valid within the approved ODD.", "Representative validation supports in-domain perception validity.", evidence_ids=["EV1"]),
        _event("e3", "t1", "Initial validation", "Support", "C2", "Runtime Monitor", "Monitoring detects low confidence, OOD inputs, and anomalous sensors.", "Runtime uncertainty is observable.", "Detected uncertainty can trigger assurance and control responses.", evidence_ids=["EV2"]),
        _event("e4", "t1", "Initial validation", "Support", "C3", "Flight Test Engineer", "Fallback tests verified hover, slowdown, and return-to-home.", "The vehicle can reach a safe state.", "Verified fallback timing supports safe degradation.", evidence_ids=["EV3"]),
        _event("e5", "t1", "Initial validation", "Support", "C4", "Cybersecurity Engineer", "Secure boot and the model hash match the validated baseline.", "The deployed model has integrity.", "Authenticated boot and matching hashes establish baseline identity.", evidence_ids=["EV4"]),
        _event("e6", "t1", "Initial validation", "Support", "C5", "Evidence Custodian", "Signed logs link model version, flight data, and evidence.", "Operational evidence is traceable.", "Signed linked records provide an auditable evidence chain.", evidence_ids=["EV5"]),
        _event("e7*", "t2", "Cyber-AI anomaly", "Undercut", "e2", "Red Team", "An adversarial cable-like pattern was missed.", "Nominal validation may not justify cyber-manipulated perception.", "The validation distribution represents operational threats.", target_kind="event", uncertainty="Argument"),
        _event("e8*", "t3", "Assurance review", "Rebut", "C4", "Integrity Monitor", "The deployed checksum differs from the approved checksum.", "The deployed model is not the validated model.", "A checksum mismatch directly counters model integrity.", uncertainty="Aleatory"),
        _event("e9*", "t3", "Assurance review", "Undermine", "e6", "Assurance Reviewer", "Required audit logs are missing or altered.", "Traceability lacks trustworthy evidence.", "Traceability requires complete authentic records.", target_kind="event", uncertainty="Epistemic"),
        _event("e10", "t4", "Mitigation & revalidation", "Mitigation", "C4", "Release Engineer", "The validated model was redeployed and its hash verified.", "Model integrity has been restored.", "Controlled redeployment plus verification restores the baseline.", evidence_ids=["EV4"], resolves=["e8*"]),
        _event("e11", "t4", "Mitigation & revalidation", "Mitigation", "C1", "AI Assurance Engineer", "The adversarial cable-pattern test was added and passed.", "Validation now covers the observed pattern.", "Targeted regression evidence resolves the undercut.", evidence_ids=["EV1"], resolves=["e7*"]),
        _event("e12", "t4", "Mitigation & revalidation", "Mitigation", "C5", "Evidence Custodian", "Logs were reconstructed and cross-checked against signed records.", "Evidence traceability has been restored.", "Independent signed records revalidate the evidence chain.", evidence_ids=["EV5"], resolves=["e9*"]),
        _event("e13", "t4", "Mitigation & revalidation", "Validation", "C0", "Independent Assessor", "All affected branches were revalidated.", "The revised top claim is acceptable with monitoring obligations.", "An assessor may accept the case after localized defeaters are resolved."),
        _event("e14", "t5", "Continuous monitoring", "Support", "C1", "Runtime Monitor", "Live confidence remains in the approved envelope.", "Perception validity remains active.", "Monitoring sustains the time-scoped fluent."),
        _event("e15", "t5", "Continuous monitoring", "Support", "C4", "Integrity Monitor", "Periodic integrity checks match the approved baseline.", "Cyber integrity remains active.", "Authenticated checks sustain integrity assurance."),
        _event("e16", "t5", "Continuous monitoring", "Support", "C5", "Evidence Custodian", "Monitoring logs are signed, archived, and reviewed.", "Evidence traceability remains active.", "Ongoing signed records sustain the evidence chain."),
    ],
    reviews=[
        ReviewDecision(
            id="R1",
            target_id="C0",
            target_kind="claim",
            reviewer="Independent Assessor",
            decision="Accepted",
            comment="Revised assurance claim accepted with continuous monitoring obligations.",
            created_at=datetime.now(timezone.utc).isoformat(),
        )
    ],
)


def load_uav_case() -> AssuranceCase:
    return deepcopy(UAV_CASE)


def blank_case() -> AssuranceCase:
    return AssuranceCase(
        title="New cybersecurity assurance case",
        description="",
        top_claim_id="C0",
        top_claim="",
    )
