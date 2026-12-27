from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_end_to_end_alert_notification_and_maintenance_flow() -> None:
    event = {
        "timestamp": "2026-12-27T08:25:00Z",
        "asset_code": "BUS-E2E-001",
        "sensor_type": "vibration",
        "value": 12.5,
        "unit": "mm_s",
    }

    risk = client.post("/api/v1/risk/evaluate?asset_criticality=5&service_impact=5", json=event)
    assert risk.status_code == 200
    body = risk.json()
    assert body["alert"]["risk"]["severity"] == "critical"
    assert body["notification"]["is_read"] is False

    notification_id = body["notification"]["notification_id"]
    notifications = client.get("/api/v1/notifications?unread_only=true")
    assert notifications.status_code == 200
    assert any(item["notification_id"] == notification_id for item in notifications.json())

    marked = client.post(f"/api/v1/notifications/{notification_id}/read")
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True

    order = client.post(
        f"/api/v1/maintenance/work-orders/from-alert/{body['alert']['alert_id']}?assigned_team=fleet-maintenance"
    )
    assert order.status_code == 200
    assert order.json()["status"] == "planned"
    assert order.json()["priority"] == "urgent"

    updated = client.patch(f"/api/v1/maintenance/work-orders/{order.json()['work_order_id']}", json={"status": "in_progress"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"

    summary = client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200
    assert summary.json()["open_work_orders"] >= 1

