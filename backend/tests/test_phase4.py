from app.alerts import AlertManager
from app.risk import RiskScorer


def risky_event() -> dict:
    return {
        "timestamp": "2026-12-27T08:25:00Z",
        "asset_code": "BUS-RISK-001",
        "sensor_type": "vibration",
        "value": 12.5,
        "unit": "mm_s",
    }


def test_risk_score_increases_with_criticality_and_impact() -> None:
    manager = AlertManager()
    low_context = manager.evaluate(risky_event(), asset_criticality=1, service_impact=1)
    assert low_context is not None
    high_context = RiskScorer().assess(
        "BUS-RISK-001", "vibration", 5, manager.processor.process(risky_event()).rule_alerts, None, 5
    )
    assert high_context.score > low_context.assessment.score
    assert high_context.severity in {"high", "critical"}


def test_alert_deduplication_and_acknowledgment() -> None:
    manager = AlertManager()
    first = manager.evaluate(risky_event(), asset_criticality=5, service_impact=5)
    second = manager.evaluate(risky_event(), asset_criticality=5, service_impact=5)
    assert first is not None
    assert second is not None
    assert first.alert_id == second.alert_id
    acknowledged = manager.acknowledge(first.alert_id)
    assert acknowledged.status == "acknowledged"
    assert acknowledged.acknowledged is True

