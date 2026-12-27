from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd
from sklearn.ensemble import IsolationForest

from app.features import FEATURE_NAMES, generate_batch_features


@dataclass(frozen=True)
class Prediction:
    model: str
    anomaly_score: float
    failure_probability: float
    severity: str
    explanation: str

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class AnomalyPredictionService:
    """Unsupervised early-warning model used until confirmed failure labels exist."""

    def __init__(self, contamination: float = 0.05) -> None:
        self.contamination = contamination
        self.model: IsolationForest | None = None

    def fit(self, telemetry: pd.DataFrame) -> None:
        features = generate_batch_features(telemetry)
        matrix = features[list(FEATURE_NAMES)].fillna(0.0)
        if len(matrix) < 5:
            raise ValueError("At least 5 telemetry rows are required to train the anomaly model")
        self.model = IsolationForest(
            n_estimators=100,
            contamination=self.contamination,
            random_state=42,
        ).fit(matrix)

    def predict(self, features: dict[str, Any]) -> Prediction | None:
        if self.model is None:
            return None
        matrix = pd.DataFrame([[features.get(name, 0.0) for name in FEATURE_NAMES]], columns=FEATURE_NAMES)
        raw_score = float(self.model.decision_function(matrix)[0])
        anomaly_score = max(0.0, min(1.0, 0.5 - raw_score))
        probability = round(anomaly_score, 4)
        severity = "critical" if probability >= 0.8 else "high" if probability >= 0.6 else "medium" if probability >= 0.4 else "low"
        return Prediction(
            model="isolation_forest_v1",
            anomaly_score=round(anomaly_score, 4),
            failure_probability=probability,
            severity=severity,
            explanation=f"Anomaly score derived from {len(FEATURE_NAMES)} telemetry features",
        )

