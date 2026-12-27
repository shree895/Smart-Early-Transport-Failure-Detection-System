from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.alerts import ManagedAlert


@dataclass
class InAppNotification:
    notification_id: str
    title: str
    message: str
    severity: str
    alert_id: str | None = None
    is_read: bool = False
    created_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class InAppNotificationService:
    def __init__(self) -> None:
        self.notifications: dict[str, InAppNotification] = {}

    def notify_alert(self, alert: ManagedAlert) -> InAppNotification:
        existing = next((n for n in self.notifications.values() if n.alert_id == alert.alert_id), None)
        if existing:
            return existing
        notification = InAppNotification(
            notification_id=str(uuid4()),
            alert_id=alert.alert_id,
            title=f"{alert.assessment.severity.upper()} transport risk",
            message=f"{alert.assessment.title}. {alert.assessment.recommended_action}.",
            severity=alert.assessment.severity,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.notifications[notification.notification_id] = notification
        return notification

    def list_notifications(self, unread_only: bool = False) -> list[InAppNotification]:
        items = list(self.notifications.values())
        if unread_only:
            items = [item for item in items if not item.is_read]
        return sorted(items, key=lambda item: item.created_at, reverse=True)

    def mark_read(self, notification_id: str) -> InAppNotification:
        if notification_id not in self.notifications:
            raise KeyError(notification_id)
        item = self.notifications[notification_id]
        item.is_read = True
        return item

