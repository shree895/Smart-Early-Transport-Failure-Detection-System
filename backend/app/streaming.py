from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from redis import Redis

from app.features import FeatureGenerator
from app.prediction import AnomalyPredictionService, Prediction
from app.rules import RuleAlert, RulesEngine


@dataclass(frozen=True)
class ProcessingResult:
    features: dict[str, Any]
    rule_alerts: list[RuleAlert]
    prediction: Prediction | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "features": self.features,
            "rule_alerts": [alert.as_dict() for alert in self.rule_alerts],
            "prediction": self.prediction.as_dict() if self.prediction else None,
        }


class StreamProcessor:
    def __init__(self, predictor: AnomalyPredictionService | None = None) -> None:
        self.features = FeatureGenerator()
        self.rules = RulesEngine()
        self.predictor = predictor or AnomalyPredictionService()

    def process(self, event: dict[str, Any]) -> ProcessingResult:
        feature_set = self.features.generate(event)
        return ProcessingResult(
            features=feature_set,
            rule_alerts=self.rules.evaluate(feature_set),
            prediction=self.predictor.predict(feature_set),
        )


class RedisStreamProcessor:
    def __init__(self, redis_client: Redis, processor: StreamProcessor, stream: str = "transport.telemetry", group: str = "failure-detectors") -> None:
        self.redis = redis_client
        self.processor = processor
        self.stream = stream
        self.group = group

    def ensure_group(self) -> None:
        try:
            self.redis.xgroup_create(self.stream, self.group, id="0", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def process_once(self, consumer: str = "worker-1", block_ms: int = 1000) -> list[ProcessingResult]:
        messages = self.redis.xreadgroup(self.group, consumer, {self.stream: ">"}, count=50, block=block_ms)
        results: list[ProcessingResult] = []
        for _, entries in messages:
            for message_id, payload in entries:
                raw = payload.get(b"data", payload.get("data"))
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8")
                result = self.processor.process(json.loads(raw))
                results.append(result)
                self.redis.xack(self.stream, self.group, message_id)
        return results

