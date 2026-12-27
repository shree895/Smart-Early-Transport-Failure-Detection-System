from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.prediction import Prediction
from app.rules import RuleAlert


@dataclass(frozen=True)
class RiskAssessment:
    score: float
    severity: str
    title: str
    description: str
    recommended_action: str
    contributing_factors: dict[str, float]

    def as_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "recommended_action": self.recommended_action,
            "contributing_factors": self.contributing_factors,
        }


class RiskScorer:
    """Combines deterministic safety rules and ML output into one operator-facing score."""

    def assess(
        self,
        asset_code: str,
        sensor_type: str,
        asset_criticality: int,
        rule_alerts: list[RuleAlert],
        prediction: Prediction | None,
        service_impact: int = 1,
    ) -> RiskAssessment:
        criticality = max(1, min(5, asset_criticality))
        impact = max(1, min(5, service_impact))
        rule_score = float(max((alert.risk_score for alert in rule_alerts), default=0))
        ml_score = float(prediction.failure_probability * 100 if prediction else 0)
        criticality_factor = 0.80 + (criticality * 0.05)
        impact_factor = 0.85 + (impact * 0.05)
        score = min(100.0, round(max(rule_score, ml_score) * criticality_factor * impact_factor, 2))
        severity = self._severity(score)

        if rule_alerts:
            primary = max(rule_alerts, key=lambda alert: alert.risk_score)
            title = f"{primary.title}: {asset_code}"
            description = primary.description
            action = primary.recommended_action
        elif prediction and prediction.failure_probability >= 0.4:
            title = f"Predicted anomaly: {asset_code}"
            description = prediction.explanation
            action = "Inspect the asset and verify recent sensor readings"
        else:
            title = f"No elevated risk: {asset_code}"
            description = f"No active rule or model risk detected for {sensor_type}"
            action = "Continue normal monitoring"

        return RiskAssessment(
            score=score,
            severity=severity,
            title=title,
            description=description,
            recommended_action=action,
            contributing_factors={
                "rule_score": rule_score,
                "ml_score": round(ml_score, 2),
                "asset_criticality": float(criticality),
                "service_impact": float(impact),
            },
        )

    @staticmethod
    def _severity(score: float) -> str:
        if score >= 85:
            return "critical"
        if score >= 70:
            return "high"
        if score >= 40:
            return "medium"
        return "low"

