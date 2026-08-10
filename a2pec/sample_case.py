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


AUTONOMOUS_VEHICLE_CASE = AssuranceCase(
    title="Autonomous vehicle perception assurance",
    description="A road-vehicle template covering sensor fusion, localization, ODD monitoring, fallback behavior, and V2X cyber integrity.",
    top_claim_id="C0",
    top_claim="The autonomous vehicle is acceptably safe for supervised urban operation within its approved ODD.",
    claims=[
        Claim("C1", "Perception robustness", "Camera, radar, and lidar perception remain robust against realistic environmental and cyber perturbations.", "F1-perceptionRobustness", owner="AV Perception Team", workflow_status="Draft"),
        Claim("C2", "Localization confidence", "Localization confidence remains bounded and observable during urban operation.", "F2-localizationConfidence", owner="Localization Team", workflow_status="Draft"),
        Claim("C3", "ODD monitoring", "The vehicle detects excursions outside the approved operational design domain.", "F3-oddMonitoring", owner="Safety Monitor Team", workflow_status="Draft"),
        Claim("C4", "Fallback maneuver", "The vehicle can perform a minimal-risk fallback maneuver when autonomy confidence is degraded.", "F4-fallbackManeuver", owner="Vehicle Safety Team", workflow_status="Draft"),
        Claim("C5", "V2X integrity", "V2X messages used by the autonomy stack are authenticated, fresh, and integrity protected.", "F5-v2xIntegrity", owner="Cybersecurity Team", workflow_status="Draft"),
    ],
    evidence=[
        EvidenceArtifact("EV1", "Urban perception validation pack", "Dataset", "repository://av/perception-validation", "Scenario coverage for vulnerable road users, weather, and occlusion.", "sha256-av-perception", "AV Perception Team", "2026-02-01", "2027-02-01", "Current", ["C1"]),
        EvidenceArtifact("EV2", "Localization confidence analysis", "Test report", "repository://av/localization-confidence", "GNSS-denied and map-localization confidence analysis.", "sha256-av-localization", "Localization Team", "2026-02-04", "2027-02-04", "Current", ["C2"]),
        EvidenceArtifact("EV3", "ODD monitor verification", "Test report", "repository://av/odd-monitor", "ODD-boundary and road-condition monitor verification.", "sha256-av-odd", "Safety Monitor Team", "2026-02-07", "2027-02-07", "Current", ["C3"]),
        EvidenceArtifact("EV4", "Minimal-risk maneuver test", "Test report", "repository://av/fallback-mrm", "Safe stop and degraded-mode maneuver evidence.", "sha256-av-fallback", "Vehicle Safety Team", "2026-02-10", "2027-02-10", "Current", ["C4"]),
        EvidenceArtifact("EV5", "V2X certificate-chain audit", "Attestation", "repository://av/v2x-certificates", "Certificate validation and freshness checks.", "sha256-av-v2x", "Cybersecurity Team", "2026-02-12", "2027-02-12", "Current", ["C5"]),
    ],
    events=[
        _event("e1", "t1", "Initial safety case", "Support", "C1", "Perception Lead", "The validation pack covers urban perception hazards.", "Perception is robust within the approved ODD.", "Representative scenario evidence supports perception robustness.", evidence_ids=["EV1"]),
        _event("e2", "t1", "Initial safety case", "Support", "C2", "Localization Lead", "Localization confidence was bounded in GNSS-denied trials.", "Localization uncertainty is observable.", "Bounded confidence supports safe autonomy decisions.", evidence_ids=["EV2"]),
        _event("e3", "t1", "Initial safety case", "Support", "C3", "Safety Monitor", "The ODD monitor detected roadworks, weather, and map-boundary changes.", "ODD excursions are detected.", "Verified monitor coverage supports ODD control.", evidence_ids=["EV3"]),
        _event("e4", "t1", "Initial safety case", "Support", "C4", "Vehicle Safety Engineer", "Minimal-risk maneuver tests met timing limits.", "Fallback behavior reaches a safe state.", "Safe degradation is supported by timing evidence.", evidence_ids=["EV4"]),
        _event("e5", "t1", "Initial safety case", "Support", "C5", "Cybersecurity Engineer", "V2X message certificates validate correctly.", "V2X inputs have cyber integrity.", "Authenticated fresh messages preserve input trust.", evidence_ids=["EV5"]),
    ],
)


CLOUD_PLATFORM_CASE = AssuranceCase(
    title="Cloud platform security assurance",
    description="A continuous assurance case for cloud workload protection, IAM, logging, vulnerability management, and incident response.",
    top_claim_id="C0",
    top_claim="The cloud platform remains acceptably secure for hosting customer workloads under the approved security baseline.",
    claims=[
        Claim("C1", "IAM least privilege", "Privileged access is least-privilege, reviewed, and protected by strong authentication.", "F1-iamLeastPrivilege", owner="Cloud Security Team", workflow_status="Accepted"),
        Claim("C2", "Security monitoring", "Security logs and detections cover identity, network, workload, and administrative events.", "F2-securityMonitoring", owner="SOC Team", workflow_status="Accepted"),
        Claim("C3", "Vulnerability management", "Critical vulnerabilities are detected, prioritized, and remediated within policy.", "F3-vulnerabilityControl", owner="Platform Engineering", workflow_status="Accepted"),
        Claim("C4", "Incident response readiness", "Incident response playbooks and escalation paths remain tested and actionable.", "F4-incidentReadiness", owner="Incident Response Team", workflow_status="Accepted"),
        Claim("C5", "Data protection", "Customer data is encrypted, backed up, and recoverable according to the approved baseline.", "F5-dataProtection", owner="Cloud Operations", workflow_status="Accepted"),
    ],
    evidence=[
        EvidenceArtifact("EV1", "IAM quarterly access review", "Audit record", "repository://cloud/iam-review-q1", "Privileged role review and MFA enforcement evidence.", "sha256-cloud-iam", "Cloud Security Team", "2026-03-01", "2026-09-01", "Current", ["C1"]),
        EvidenceArtifact("EV2", "SIEM coverage matrix", "Runtime log", "repository://cloud/siem-coverage", "Log-source coverage and detection mapping.", "sha256-cloud-siem", "SOC Team", "2026-03-03", "2026-09-03", "Current", ["C2"]),
        EvidenceArtifact("EV3", "Container vulnerability scan", "Test report", "repository://cloud/vulnerability-scan", "Container and dependency scan results.", "sha256-cloud-vuln", "Platform Engineering", "2026-03-05", "2026-09-05", "Current", ["C3"]),
        EvidenceArtifact("EV4", "Incident response tabletop", "Test report", "repository://cloud/ir-tabletop", "Ransomware and credential-theft response exercise.", "sha256-cloud-ir", "Incident Response Team", "2026-03-07", "2027-03-07", "Current", ["C4"]),
        EvidenceArtifact("EV5", "KMS and backup attestation", "Attestation", "repository://cloud/kms-backup", "Encryption-key and backup-restore attestation.", "sha256-cloud-data", "Cloud Operations", "2026-03-10", "2026-09-10", "Current", ["C5"]),
    ],
    events=[
        _event("e1", "t1", "Baseline assurance", "Support", "C1", "Cloud Security Lead", "The IAM review found no unapproved privileged users.", "IAM least privilege is currently satisfied.", "Periodic review plus MFA evidence supports privileged-access control.", evidence_ids=["EV1"]),
        _event("e2", "t1", "Baseline assurance", "Support", "C2", "SOC Analyst", "The SIEM coverage matrix includes identity, network, and workload events.", "Monitoring coverage is adequate.", "Observable security events can trigger assurance updates.", evidence_ids=["EV2"]),
        _event("e3", "t1", "Baseline assurance", "Support", "C3", "Platform Engineer", "The container scan found no unresolved critical findings.", "Critical vulnerabilities are controlled.", "Clean scans support vulnerability-control assurance.", evidence_ids=["EV3"]),
        _event("e4", "t1", "Baseline assurance", "Support", "C4", "IR Lead", "The incident-response tabletop met escalation and containment objectives.", "Incident response is ready.", "Tested playbooks support readiness claims.", evidence_ids=["EV4"]),
        _event("e5", "t1", "Baseline assurance", "Support", "C5", "Cloud Operations", "KMS rotation and backup restoration succeeded.", "Data protection controls are active.", "Encryption and restore tests support data-protection assurance.", evidence_ids=["EV5"]),
        _event("e6*", "t2", "IAM misconfiguration", "Undercut", "e1", "Cloud Security Scanner", "A break-glass role retained broad administrator permissions after the review.", "The access review may not justify least privilege.", "Least-privilege assurance assumes no unmanaged privileged exceptions.", target_kind="event", uncertainty="Argument"),
        _event("e7*", "t3", "Monitoring gap review", "Undermine", "e2", "SOC Reviewer", "A new managed database service was not forwarding audit logs.", "Monitoring evidence is incomplete for the new service.", "Monitoring coverage requires all critical services to emit auditable logs.", target_kind="event", uncertainty="Epistemic"),
        _event("e8", "t4", "Remediation and validation", "Mitigation", "C1", "Cloud Security Lead", "The break-glass role was constrained and reapproved.", "IAM least privilege has been restored.", "Policy correction and independent review resolve the undercut.", evidence_ids=["EV1"], resolves=["e6*"]),
        _event("e9", "t4", "Remediation and validation", "Mitigation", "C2", "SOC Engineer", "The database audit-log connector was enabled and tested.", "Monitoring coverage includes the new service.", "Connector validation resolves the monitoring-evidence gap.", evidence_ids=["EV2"], resolves=["e7*"]),
        _event("e10", "t4", "Remediation and validation", "Validation", "C0", "Security Assessor", "All impacted cloud-security branches were revalidated.", "The revised cloud assurance baseline is acceptable.", "Resolved defeaters and updated evidence support top-claim acceptance."),
        _event("e11", "t5", "Continuous monitoring", "Support", "C2", "SOC Analyst", "No high-severity detections remain open after daily monitoring.", "Security monitoring remains active.", "Ongoing detection review sustains the fluent."),
        _event("e12", "t5", "Continuous monitoring", "Support", "C3", "Platform Engineer", "Daily critical-vulnerability scans remain clean.", "Vulnerability control remains active.", "Continuous scans sustain vulnerability assurance.", evidence_ids=["EV3"]),
    ],
    reviews=[
        ReviewDecision("R1", "C0", "claim", "Security Assessor", "Accepted", "Cloud baseline accepted after IAM and monitoring remediation.", datetime.now(timezone.utc).isoformat())
    ],
)


IOT_MEDICAL_CASE = AssuranceCase(
    title="IoT medical device security assurance",
    description="A medical-device assurance case covering firmware integrity, secure update, encrypted telemetry, fail-safe behavior, and post-market monitoring.",
    top_claim_id="C0",
    top_claim="The connected medical device remains acceptably cyber-secure for safe clinical use under its approved operating constraints.",
    claims=[
        Claim("C1", "Firmware integrity", "Device firmware is authentic, measured, and protected against unauthorized modification.", "F1-firmwareIntegrity", owner="Device Security Team", workflow_status="Accepted"),
        Claim("C2", "Secure update", "Software updates are signed, rollback-protected, and deployed through an approved process.", "F2-secureUpdate", owner="Release Engineering", workflow_status="Accepted"),
        Claim("C3", "Telemetry privacy", "Clinical telemetry is encrypted in transit and protected against unauthorized disclosure.", "F3-telemetryPrivacy", owner="Privacy Engineering", workflow_status="Accepted"),
        Claim("C4", "Clinical fail-safe", "The device enters a clinically safe mode when cyber assumptions become unreliable.", "F4-clinicalFailSafe", owner="Clinical Safety Team", workflow_status="Accepted"),
        Claim("C5", "Post-market monitoring", "Field signals, vulnerability disclosures, and device logs are monitored for assurance updates.", "F5-postMarketMonitoring", owner="Post-Market Surveillance", workflow_status="Accepted"),
    ],
    evidence=[
        EvidenceArtifact("EV1", "Secure boot attestation", "Attestation", "repository://iot-med/secure-boot", "Measured boot and firmware-signature evidence.", "sha256-iot-boot", "Device Security Team", "2026-04-01", "2027-04-01", "Current", ["C1"]),
        EvidenceArtifact("EV2", "Update pipeline validation", "Test report", "repository://iot-med/update-pipeline", "Signed update and rollback-protection test results.", "sha256-iot-update", "Release Engineering", "2026-04-03", "2027-04-03", "Current", ["C2"]),
        EvidenceArtifact("EV3", "Telemetry encryption assessment", "Certificate", "repository://iot-med/telemetry-tls", "Transport encryption and certificate-pinning assessment.", "sha256-iot-telemetry", "Privacy Engineering", "2026-04-05", "2027-04-05", "Current", ["C3"]),
        EvidenceArtifact("EV4", "Clinical safe-mode verification", "Test report", "repository://iot-med/safe-mode", "Safe-mode and alarm behavior evidence.", "sha256-iot-safe", "Clinical Safety Team", "2026-04-08", "2027-04-08", "Current", ["C4"]),
        EvidenceArtifact("EV5", "Field monitoring dashboard export", "Runtime log", "repository://iot-med/field-monitoring", "Fleet security telemetry and vulnerability watch records.", "sha256-iot-monitor", "Post-Market Surveillance", "2026-04-10", "2026-10-10", "Current", ["C5"]),
    ],
    events=[
        _event("e1", "t1", "Premarket validation", "Support", "C1", "Device Security Lead", "Secure boot attestation matches approved firmware.", "Firmware integrity is established.", "Measured boot establishes firmware authenticity.", evidence_ids=["EV1"]),
        _event("e2", "t1", "Premarket validation", "Support", "C2", "Release Engineer", "Signed update and rollback-protection tests passed.", "The update path is secure.", "Update validation supports deployment-control assurance.", evidence_ids=["EV2"]),
        _event("e3", "t1", "Premarket validation", "Support", "C3", "Privacy Engineer", "Telemetry encryption assessment confirmed TLS and certificate pinning.", "Telemetry privacy controls are active.", "Cryptographic channel validation supports privacy assurance.", evidence_ids=["EV3"]),
        _event("e4", "t1", "Premarket validation", "Support", "C4", "Clinical Safety Engineer", "Safe-mode tests maintained clinical safety constraints.", "Clinical fail-safe behavior is ready.", "Verified safe-mode behavior supports safety assurance.", evidence_ids=["EV4"]),
        _event("e5", "t1", "Premarket validation", "Support", "C5", "Surveillance Lead", "Field monitoring collects device security signals.", "Post-market monitoring is active.", "Continuous fleet visibility supports living assurance.", evidence_ids=["EV5"]),
        _event("e6*", "t2", "Field update anomaly", "Undercut", "e2", "Release Auditor", "A pilot update package lacked rollback metadata.", "The update-pipeline evidence may not justify rollback protection.", "Secure update assurance assumes rollback metadata is enforced.", target_kind="event", uncertainty="Argument"),
        _event("e7*", "t3", "Privacy review", "Rebut", "C3", "Privacy Reviewer", "A gateway configuration used an expired telemetry certificate.", "Telemetry privacy was not fully protected during the review window.", "Expired certificates directly counter the telemetry privacy claim.", uncertainty="Aleatory"),
        _event("e8", "t4", "Corrective action", "Mitigation", "C2", "Release Engineer", "Rollback metadata checks were made mandatory in the update pipeline.", "The secure update process has been restored.", "Automated gate enforcement resolves the rollback undercut.", evidence_ids=["EV2"], resolves=["e6*"]),
        _event("e9", "t4", "Corrective action", "Mitigation", "C3", "Privacy Engineer", "The telemetry certificate was rotated and gateway mTLS was revalidated.", "Telemetry privacy is restored.", "Certificate rotation and mTLS validation resolve the rebuttal.", evidence_ids=["EV3"], resolves=["e7*"]),
        _event("e10", "t4", "Clinical assurance review", "Validation", "C0", "Clinical Security Assessor", "Corrective actions were independently reviewed.", "The medical-device security case is acceptable with monitoring.", "Resolved defeaters and clinical review revalidate the top claim."),
        _event("e11", "t5", "Post-market monitoring", "Support", "C5", "Surveillance Lead", "No unresolved field cyber-safety signals remain open.", "Post-market monitoring remains active.", "Ongoing field surveillance sustains assurance.", evidence_ids=["EV5"]),
    ],
    reviews=[
        ReviewDecision("R1", "C0", "claim", "Clinical Security Assessor", "Accepted", "Accepted after update-pipeline and telemetry corrective action.", datetime.now(timezone.utc).isoformat())
    ],
)


SATELLITE_COMMUNICATIONS_CASE = AssuranceCase(
    title="Satellite communications assurance",
    description="A mission-assurance example for command authentication, link integrity, anti-jamming response, ground monitoring, and safe-mode fallback.",
    top_claim_id="C0",
    top_claim="The satellite communications segment remains acceptably cyber-resilient for mission operations under the approved threat model.",
    claims=[
        Claim("C1", "Command authentication", "Uplink commands are authenticated, authorized, and protected against replay.", "F1-commandAuthentication", owner="Mission Security Team", workflow_status="Accepted"),
        Claim("C2", "Link integrity", "Telemetry and command links preserve integrity under nominal mission conditions.", "F2-linkIntegrity", owner="Communications Team", workflow_status="Accepted"),
        Claim("C3", "Jamming resilience", "The communications segment detects and mitigates jamming or spoofing attempts.", "F3-jammingResilience", owner="RF Operations", workflow_status="Accepted"),
        Claim("C4", "Ground station monitoring", "Ground stations collect security-relevant telemetry and alert on suspicious behavior.", "F4-groundMonitoring", owner="Ground Segment Team", workflow_status="Accepted"),
        Claim("C5", "Safe-mode continuity", "The spacecraft can enter a mission-safe communication posture when link trust is degraded.", "F5-safeModeContinuity", owner="Mission Operations", workflow_status="Accepted"),
    ],
    evidence=[
        EvidenceArtifact("EV1", "Command-authentication key ceremony", "Attestation", "repository://satcom/key-ceremony", "Key ceremony and command authorization records.", "sha256-sat-auth", "Mission Security Team", "2026-05-01", "2027-05-01", "Current", ["C1"]),
        EvidenceArtifact("EV2", "Link-integrity test report", "Test report", "repository://satcom/link-integrity", "Telemetry and command integrity verification.", "sha256-sat-link", "Communications Team", "2026-05-04", "2027-05-04", "Current", ["C2"]),
        EvidenceArtifact("EV3", "Anti-jam exercise report", "Test report", "repository://satcom/anti-jam", "Frequency-hopping and detection exercise results.", "sha256-sat-jam", "RF Operations", "2026-05-08", "2027-05-08", "Current", ["C3"]),
        EvidenceArtifact("EV4", "Ground station SIEM export", "Runtime log", "repository://satcom/ground-siem", "Ground station security monitoring coverage.", "sha256-sat-ground", "Ground Segment Team", "2026-05-10", "2026-11-10", "Current", ["C4"]),
        EvidenceArtifact("EV5", "Safe-mode rehearsal evidence", "Test report", "repository://satcom/safe-mode", "Safe-mode communication rehearsal.", "sha256-sat-safe", "Mission Operations", "2026-05-12", "2027-05-12", "Current", ["C5"]),
    ],
    events=[
        _event("e1", "t1", "Mission baseline", "Support", "C1", "Mission Security Lead", "The key ceremony and authorization records were approved.", "Command authentication is active.", "Approved key custody supports command trust.", evidence_ids=["EV1"]),
        _event("e2", "t1", "Mission baseline", "Support", "C2", "Communications Engineer", "Link-integrity tests passed for telemetry and command channels.", "Link integrity is active.", "Verified link checks support integrity assurance.", evidence_ids=["EV2"]),
        _event("e3", "t1", "Mission baseline", "Support", "C3", "RF Operations", "Anti-jam exercise objectives were met.", "Jamming resilience is active.", "Exercise evidence supports RF resilience.", evidence_ids=["EV3"]),
        _event("e4", "t1", "Mission baseline", "Support", "C4", "Ground Segment Analyst", "Ground station SIEM coverage includes command, operator, and network events.", "Ground monitoring is active.", "Security telemetry supports monitoring assurance.", evidence_ids=["EV4"]),
        _event("e5", "t1", "Mission baseline", "Support", "C5", "Mission Operator", "Safe-mode communication rehearsal succeeded.", "Safe-mode continuity is active.", "Rehearsed procedures support continuity assurance.", evidence_ids=["EV5"]),
        _event("e6*", "t2", "RF interference event", "Undercut", "e3", "RF Analyst", "A narrow-band interference event bypassed the initial detection threshold.", "The anti-jam exercise may not justify current jamming resilience.", "Jamming assurance assumes detection thresholds cover observed interference.", target_kind="event", uncertainty="Argument"),
        _event("e7*", "t3", "Ground review", "Undermine", "e4", "Ground Security Reviewer", "One backup ground station lacked command-audit forwarding.", "Ground monitoring evidence is incomplete.", "Monitoring evidence requires all command-capable stations.", target_kind="event", uncertainty="Epistemic"),
        _event("e8", "t4", "Mission mitigation", "Mitigation", "C3", "RF Operations", "Detection thresholds were tuned and retested against the observed interference.", "Jamming resilience has been restored.", "Retesting against the observed signal resolves the undercut.", evidence_ids=["EV3"], resolves=["e6*"]),
        _event("e9", "t4", "Mission mitigation", "Mitigation", "C4", "Ground Segment Team", "Backup-station command-audit forwarding was enabled and verified.", "Ground monitoring is complete.", "Coverage validation resolves the evidence gap.", evidence_ids=["EV4"], resolves=["e7*"]),
        _event("e10", "t4", "Mission assurance review", "Validation", "C0", "Mission Assurance Board", "RF and ground-station mitigations were accepted.", "The communications assurance case is revalidated.", "Independent board review accepts the revised mission baseline."),
        _event("e11", "t5", "Mission monitoring", "Support", "C2", "Communications Engineer", "Link-integrity checks remained nominal during continuous monitoring.", "Link integrity remains active.", "Periodic checks sustain link assurance.", evidence_ids=["EV2"]),
        _event("e12", "t5", "Mission monitoring", "Support", "C4", "Ground Segment Analyst", "Ground SIEM forwarding remains healthy across command-capable stations.", "Ground monitoring remains active.", "Ongoing telemetry sustains monitoring assurance.", evidence_ids=["EV4"]),
    ],
    reviews=[
        ReviewDecision("R1", "C0", "claim", "Mission Assurance Board", "Accepted", "Accepted after RF-threshold and backup-ground-station monitoring mitigations.", datetime.now(timezone.utc).isoformat())
    ],
)


AI_MODEL_DRIFT_CASE = AssuranceCase(
    title="AI model monitoring and drift assurance",
    description="A living assurance case for AI model performance, drift detection, data quality, retraining governance, and audit traceability.",
    top_claim_id="C0",
    top_claim="The deployed AI model remains acceptably reliable and cyber-safe under monitored operating conditions.",
    claims=[
        Claim("C1", "Model performance", "The deployed model maintains approved performance and safety thresholds for the target population.", "F1-modelPerformance", owner="Model Assurance Team", workflow_status="Accepted"),
        Claim("C2", "Drift detection", "Input, concept, and performance drift are monitored and escalated within policy.", "F2-driftDetection", owner="ML Operations", workflow_status="Accepted"),
        Claim("C3", "Data quality", "Training and monitoring data are representative, labeled, and protected against poisoning.", "F3-dataQuality", owner="Data Governance Team", workflow_status="Accepted"),
        Claim("C4", "Retraining governance", "Model retraining, approval, and rollback follow controlled governance.", "F4-retrainingGovernance", owner="Model Governance Board", workflow_status="Accepted"),
        Claim("C5", "Audit traceability", "Model versions, datasets, decisions, and monitoring signals remain traceable.", "F5-auditTraceability", owner="AI Assurance Registry", workflow_status="Accepted"),
    ],
    evidence=[
        EvidenceArtifact("EV1", "Model validation report", "Test report", "repository://ai/validation-v8", "Performance, fairness, and safety threshold validation.", "sha256-ai-validation", "Model Assurance Team", "2026-06-01", "2026-12-01", "Current", ["C1"]),
        EvidenceArtifact("EV2", "Drift-monitor dashboard export", "Runtime log", "repository://ai/drift-monitor", "Input and performance drift monitor export.", "sha256-ai-drift", "ML Operations", "2026-06-03", "2026-12-03", "Current", ["C2"]),
        EvidenceArtifact("EV3", "Dataset lineage record", "Dataset", "repository://ai/data-lineage", "Dataset lineage, labeling, and poisoning checks.", "sha256-ai-data", "Data Governance Team", "2026-06-05", "2026-12-05", "Current", ["C3"]),
        EvidenceArtifact("EV4", "Model approval record", "Audit record", "repository://ai/model-approval", "Approval, rollback, and deployment gate records.", "sha256-ai-approval", "Model Governance Board", "2026-06-07", "2027-06-07", "Current", ["C4"]),
        EvidenceArtifact("EV5", "Model registry audit export", "Attestation", "repository://ai/model-registry", "Model registry versions, signatures, and links.", "sha256-ai-registry", "AI Assurance Registry", "2026-06-10", "2027-06-10", "Current", ["C5"]),
    ],
    events=[
        _event("e1", "t1", "Model release assurance", "Support", "C1", "Model Validator", "The model validation report met approved performance and safety thresholds.", "Model performance is acceptable.", "Validation evidence supports release assurance.", evidence_ids=["EV1"]),
        _event("e2", "t1", "Model release assurance", "Support", "C2", "ML Ops Engineer", "Drift monitors are configured for input, concept, and performance drift.", "Drift detection is active.", "Configured monitors support living assurance.", evidence_ids=["EV2"]),
        _event("e3", "t1", "Model release assurance", "Support", "C3", "Data Steward", "Dataset lineage and poisoning checks are complete.", "Data quality is acceptable.", "Traceable clean data supports data-quality assurance.", evidence_ids=["EV3"]),
        _event("e4", "t1", "Model release assurance", "Support", "C4", "Governance Chair", "Approval and rollback gates were recorded.", "Retraining governance is active.", "Controlled gates support governance assurance.", evidence_ids=["EV4"]),
        _event("e5", "t1", "Model release assurance", "Support", "C5", "Registry Owner", "The model registry links model, data, and decision records.", "Audit traceability is active.", "Linked registry records support auditability.", evidence_ids=["EV5"]),
        _event("e6*", "t2", "Drift alert", "Rebut", "C1", "Drift Monitor", "Performance on a monitored segment dropped below the approved threshold.", "Model performance is no longer acceptable for that segment.", "Threshold breach directly counters the performance claim.", uncertainty="Aleatory", evidence_ids=["EV2"]),
        _event("e7*", "t3", "Data-quality review", "Undermine", "e3", "Data Reviewer", "Labels for the affected segment were sparse and delayed.", "Data-quality evidence is incomplete for the drifted segment.", "Data-quality assurance requires representative labeled monitoring data.", target_kind="event", uncertainty="Epistemic"),
        _event("e8", "t4", "Retraining and validation", "Mitigation", "C3", "Data Steward", "Additional labels were collected and poisoning checks passed.", "Data quality for the affected segment is restored.", "Supplemental labels and checks resolve the evidence gap.", evidence_ids=["EV3"], resolves=["e7*"]),
        _event("e9", "t4", "Retraining and validation", "Mitigation", "C1", "Model Validator", "A revalidated model recovered performance on the affected segment.", "Model performance has been restored.", "Targeted revalidation resolves the performance rebuttal.", evidence_ids=["EV1"], resolves=["e6*"]),
        _event("e10", "t4", "Governance decision", "Validation", "C0", "Model Governance Board", "The retrained model and updated monitoring obligations were approved.", "The AI assurance case is revalidated.", "Governance approval accepts the resolved assurance update.", evidence_ids=["EV4"]),
        _event("e11", "t5", "Continuous model monitoring", "Support", "C2", "ML Ops Engineer", "Drift monitors remain in-range for the affected segment.", "Drift detection remains active.", "Ongoing monitor evidence sustains drift assurance.", evidence_ids=["EV2"]),
        _event("e12", "t5", "Continuous model monitoring", "Support", "C5", "Registry Owner", "The registry links the revalidated model, data update, and approval decision.", "Audit traceability remains active.", "Linked records sustain traceability assurance.", evidence_ids=["EV5"]),
    ],
    reviews=[
        ReviewDecision("R1", "C0", "claim", "Model Governance Board", "Accepted", "Accepted after targeted relabeling, retraining, and revalidation.", datetime.now(timezone.utc).isoformat())
    ],
)


EXAMPLE_CASES: dict[str, AssuranceCase] = {
    "UAV detect-and-avoid": UAV_CASE,
    "Cloud platform security": CLOUD_PLATFORM_CASE,
    "IoT medical device security": IOT_MEDICAL_CASE,
    "Satellite communications": SATELLITE_COMMUNICATIONS_CASE,
    "AI model monitoring and drift": AI_MODEL_DRIFT_CASE,
}

DOMAIN_TEMPLATES: dict[str, AssuranceCase] = dict(EXAMPLE_CASES)


def example_case_names() -> list[str]:
    return list(EXAMPLE_CASES)


def template_case_names() -> list[str]:
    return list(DOMAIN_TEMPLATES)


def load_example_case(name: str) -> AssuranceCase:
    return deepcopy(EXAMPLE_CASES.get(name, UAV_CASE))


def load_domain_template(name: str) -> AssuranceCase:
    return deepcopy(DOMAIN_TEMPLATES.get(name, UAV_CASE))


def starter_case_from_template(name: str) -> AssuranceCase:
    case = load_domain_template(name)
    case.title = f"New {name.lower()} assurance case"
    case.description = f"Guided AΒ²PEC starter template for {name.lower()} cybersecurity assurance."
    case.events = [
        event
        for event in case.events
        if event.kind == "Support" and event.time == "t1"
    ]
    case.reviews = []
    for claim in case.claims:
        claim.workflow_status = "Draft"
    return case


def load_uav_case() -> AssuranceCase:
    return deepcopy(UAV_CASE)


def blank_case() -> AssuranceCase:
    return AssuranceCase(
        title="New cybersecurity assurance case",
        description="",
        top_claim_id="C0",
        top_claim="",
    )
