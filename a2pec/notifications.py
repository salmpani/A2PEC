"""In-app notifications derived from governance and assurance health."""

from __future__ import annotations

from dataclasses import dataclass

from .health import HealthReport


@dataclass
class Notification:
    level: str
    title: str
    message: str
    target_id: str


def build_notifications(health: HealthReport) -> list[Notification]:
    labels = {
        "UNRESOLVED_DEFEATER": "Open defeater",
        "EXPIRED_EVIDENCE": "Evidence expired",
        "EXPIRING_EVIDENCE": "Evidence renewal due",
        "OVERDUE_REVIEW": "Review overdue",
        "TOP_CLAIM_UNAPPROVED": "Approval required",
        "INVALID_EVIDENCE": "Evidence invalid",
        "REVIEW_STATUS": "Review action required",
    }
    notifications = [
        Notification(issue.severity, labels[issue.code], issue.message, issue.node_id)
        for issue in health.issues
        if issue.code in labels
    ]
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(notifications, key=lambda item: (order.get(item.level, 3), item.title, item.target_id))
