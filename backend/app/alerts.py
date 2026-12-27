from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.risk import RiskAssessment, RiskScorer
from app.streaming import ProcessingResult, StreamProcessor


@dataclass
class ManagedAlert:
    alert_id: str
    asset_code: str
    sensor_type: str
    assessment: RiskAssessment
    status: str = "open"
    acknowledged: bool = False
    created_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "asset_code": self.asset_code,
            "sensor_type": self.sensor_type,
            "status": self.status,
            "acknowledged": self.acknowledged,
            "created_at": self.created_at,
            "risk": self.assessment.as_dict(),
        }


class AlertManager:
    def __init__(self, processor: StreamProcessor | None = None, scorer: RiskScorer | None = None) -> None:
        self.processor = processor or StreamProcessor()
        self.scorer = scorer or RiskScorer()
        self.alerts: dict[str, ManagedAlert] = {}
        self._fingerprints: dict[str, str] = {}

    def evaluate(self, event: dict[str, Any], asset_criticality: int = 3, service_impact: int = 1) -> ManagedAlert | None:
        result: ProcessingResult = self.processor.process(event)
        assessment = self.scorer.assess(
            asset_code=str(event["asset_code"]),
            sensor_type=str(event["sensor_type"]),
            asset_criticality=asset_criticality,
            rule_alerts=result.rule_alerts,
            prediction=result.prediction,
            service_impact=service_impact,
        )
        if assessment.severity == "low":
            return None
        fingerprint = self._fingerprint(event, assessment)
        existing_id = self._fingerprints.get(fingerprint)
        if existing_id:
            return self.alerts[existing_id]
        alert_id = hashlib.sha256(fingerprint.encode()).hexdigest()[:16]
        alert = ManagedAlert(
            alert_id=alert_id,
            asset_code=str(event["asset_code"]),
            sensor_type=str(event["sensor_type"]),
            assessment=assessment,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.alerts[alert_id] = alert
        self._fingerprints[fingerprint] = alert_id
        return alert

    def acknowledge(self, alert_id: str) -> ManagedAlert:
        if alert_id not in self.alerts:
            raise KeyError(alert_id)
        alert = self.alerts[alert_id]
        alert.acknowledged = True
        alert.status = "acknowledged"
        return alert

    def list_alerts(self) -> list[ManagedAlert]:
        return sorted(self.alerts.values(), key=lambda alert: alert.created_at, reverse=True)

    @staticmethod
    def _fingerprint(event: dict[str, Any], assessment: RiskAssessment) -> str:
        return "|".join((str(event["asset_code"]), str(event["sensor_type"]), assessment.title))

