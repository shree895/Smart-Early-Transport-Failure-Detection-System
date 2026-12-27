from pathlib import Path

import pandas as pd

from app.features import FeatureGenerator, generate_batch_features
from app.prediction import AnomalyPredictionService
from app.rules import RulesEngine
from app.streaming import StreamProcessor


def sample_frame() -> pd.DataFrame:
    return pd.read_csv(Path(__file__).parents[2] / "data" / "sample_transport_telemetry.csv")


def test_batch_feature_generation() -> None:
    features = generate_batch_features(sample_frame())
    assert len(features) == 18
    assert {"delta", "rolling_mean", "rolling_std", "z_score"}.issubset(features.columns)


def test_rules_detect_high_vibration() -> None:
    generator = FeatureGenerator()
    engine = RulesEngine()
    for value in [2.1, 2.4, 2.2, 2.8, 3.1, 12.5]:
        features = generator.generate({
            "timestamp": "2026-12-27T08:00:00Z",
            "asset_code": "BUS-001",
            "sensor_type": "vibration",
            "value": value,
            "unit": "mm_s",
        })
    alerts = engine.evaluate(features)
    assert any(alert.rule_id == "VIBRATION_HIGH" for alert in alerts)


def test_stream_processor_returns_rules_and_prediction() -> None:
    frame = sample_frame()
    predictor = AnomalyPredictionService()
    predictor.fit(frame)
    processor = StreamProcessor(predictor)
    result = processor.process({
        "timestamp": "2026-12-27T08:30:00Z",
        "asset_code": "BUS-001",
        "sensor_type": "vibration",
        "value": 12.5,
        "unit": "mm_s",
    })
    assert result.prediction is not None
    assert any(alert.rule_id == "VIBRATION_HIGH" for alert in result.rule_alerts)

