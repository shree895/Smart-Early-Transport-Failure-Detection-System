from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class RuleAlert:
    rule_id: str
    severity: str
    title: str
    description: str
    recommended_action: str
    risk_score: int

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass(frozen=True)
class Rule:
    rule_id: str
    title: str
    severity: str
    risk_score: int
    predicate: Callable[[dict[str, Any]], bool]
    description: Callable[[dict[str, Any]], str]
    recommended_action: str


class RulesEngine:
    def __init__(self, rules: list[Rule] | None = None) -> None:
        self.rules = rules or self.default_rules()

    @staticmethod
    def default_rules() -> list[Rule]:
        return [
            Rule("TEMP_HIGH", "High engine temperature", "high", 80,
                 lambda f: f["sensor_type"] == "engine_temperature" and f["value"] >= 90,
                 lambda f: f"Temperature reached {f['value']:.1f} {f['unit']}",
                 "Inspect cooling and engine systems immediately"),
            Rule("VIBRATION_HIGH", "Abnormal vibration", "high", 85,
                 lambda f: f["sensor_type"] == "vibration" and f["value"] >= 8,
                 lambda f: f"Vibration reached {f['value']:.2f} {f['unit']}",
                 "Inspect rotating and structural components"),
            Rule("RAPID_CHANGE", "Rapid sensor change", "medium", 65,
                 lambda f: abs(f["delta"]) >= 5,
                 lambda f: f"Sensor changed by {f['delta']:.2f} {f['unit']} since the previous reading",
                 "Review the asset trend and verify the sensor"),
            Rule("STATISTICAL_ANOMALY", "Statistical anomaly", "medium", 60,
                 lambda f: abs(f["z_score"]) >= 3 and f["history_count"] >= 4,
                 lambda f: f"Reading is {f['z_score']:.2f} standard deviations from its rolling baseline",
                 "Perform a targeted inspection and check sensor calibration"),
        ]

    def evaluate(self, features: dict[str, Any]) -> list[RuleAlert]:
        alerts: list[RuleAlert] = []
        for rule in self.rules:
            if rule.predicate(features):
                alerts.append(RuleAlert(
                    rule_id=rule.rule_id,
                    severity=rule.severity,
                    title=rule.title,
                    description=rule.description(features),
                    recommended_action=rule.recommended_action,
                    risk_score=rule.risk_score,
                ))
        return alerts

