"""Normalize common external assurance signals into A²PEC proof-events."""

from __future__ import annotations

from typing import Any

from .schema import ProofEvent


def normalize_webhook(
    source: str,
    payload: dict[str, Any],
    *,
    event_id: str,
    target_claim: str,
    time: str,
    stage: str = "External assurance signal",
) -> ProofEvent:
    source = source.lower()
    if source == "github":
        workflow = payload.get("workflow_run", payload.get("check_run", payload))
        conclusion = str(workflow.get("conclusion") or workflow.get("status") or "unknown").lower()
        passed = conclusion in {"success", "completed", "passed"}
        summary = workflow.get("name") or workflow.get("display_title") or "GitHub workflow"
        actor = payload.get("sender", {}).get("login", "GitHub Actions")
    elif source == "gitlab":
        conclusion = str(payload.get("object_attributes", {}).get("status") or payload.get("status") or "unknown").lower()
        passed = conclusion in {"success", "passed"}
        summary = payload.get("object_attributes", {}).get("name") or payload.get("build_name") or "GitLab pipeline"
        actor = payload.get("user_name") or "GitLab CI"
    elif source == "mlflow":
        conclusion = str(payload.get("status") or payload.get("validation_status") or "unknown").lower()
        passed = conclusion in {"success", "passed", "validated", "finished"}
        summary = payload.get("run_name") or payload.get("model_name") or "MLflow validation"
        actor = payload.get("user") or "MLflow"
    elif source == "siem":
        severity = str(payload.get("severity") or payload.get("priority") or "medium").lower()
        passed = severity in {"informational", "info", "low", "resolved"}
        conclusion = severity
        summary = payload.get("title") or payload.get("rule_name") or "SIEM alert"
        actor = payload.get("source") or "SIEM"
    else:
        conclusion = str(payload.get("status") or payload.get("result") or "unknown").lower()
        passed = bool(payload.get("passed", conclusion in {"success", "passed", "ok", "resolved"}))
        summary = payload.get("title") or payload.get("name") or "External assurance event"
        actor = payload.get("actor") or source.title() or "External system"

    kind = "Support" if passed else "Rebut"
    return ProofEvent(
        id=event_id,
        time=time,
        stage=stage,
        kind=kind,
        target_id=target_claim,
        actor=actor,
        premise=f"{summary} reported status {conclusion}.",
        local_claim=f"{summary} {'supports' if passed else 'challenges'} the assurance claim.",
        warrant="Authenticated external assessment results are relevant operational evidence.",
        uncertainty="None" if passed else "Epistemic",
    )
