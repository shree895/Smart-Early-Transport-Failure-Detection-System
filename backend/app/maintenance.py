from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass
class WorkOrder:
    work_order_id: str
    asset_code: str
    priority: str
    work_type: str
    description: str
    assigned_team: str | None = None
    status: str = "planned"
    alert_id: str | None = None
    created_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class MaintenanceService:
    def __init__(self) -> None:
        self.work_orders: dict[str, WorkOrder] = {}

    def create_from_alert(self, alert: Any, assigned_team: str | None = None) -> WorkOrder:
        priority = "urgent" if alert.assessment.severity == "critical" else alert.assessment.severity
        order = WorkOrder(
            work_order_id=str(uuid4()),
            alert_id=alert.alert_id,
            asset_code=alert.asset_code,
            priority=priority,
            work_type="inspection",
            description=alert.assessment.recommended_action,
            assigned_team=assigned_team,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.work_orders[order.work_order_id] = order
        return order

    def create(self, asset_code: str, priority: str, work_type: str, description: str, assigned_team: str | None = None) -> WorkOrder:
        order = WorkOrder(
            work_order_id=str(uuid4()),
            asset_code=asset_code,
            priority=priority,
            work_type=work_type,
            description=description,
            assigned_team=assigned_team,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.work_orders[order.work_order_id] = order
        return order

    def list(self, status: str | None = None) -> list[WorkOrder]:
        items = list(self.work_orders.values())
        if status:
            items = [item for item in items if item.status == status]
        return sorted(items, key=lambda item: item.created_at, reverse=True)

    def update_status(self, work_order_id: str, status: str) -> WorkOrder:
        if work_order_id not in self.work_orders:
            raise KeyError(work_order_id)
        allowed = {"planned", "assigned", "in_progress", "complete", "cancelled"}
        if status not in allowed:
            raise ValueError(f"Unsupported work order status: {status}")
        order = self.work_orders[work_order_id]
        order.status = status
        return order

