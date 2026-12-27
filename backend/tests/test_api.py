from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_liveness() -> None:
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_stream_process_endpoint() -> None:
    response = client.post("/api/v1/stream/process", json={
        "timestamp": "2026-12-27T08:00:00Z",
        "asset_code": "BUS-API-001",
        "sensor_type": "vibration",
        "value": 10.0,
        "unit": "mm_s",
    })
    assert response.status_code == 200
    assert response.json()["features"]["sensor_type"] == "vibration"
    assert response.json()["rule_alerts"][0]["rule_id"] == "VIBRATION_HIGH"

