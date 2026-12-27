from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd


FEATURE_NAMES = (
    "value",
    "delta",
    "rolling_mean",
    "rolling_std",
    "rolling_min",
    "rolling_max",
    "z_score",
)


@dataclass
class FeatureGenerator:
    window_size: int = 5

    def __post_init__(self) -> None:
        self._history: dict[tuple[str, str], deque[float]] = defaultdict(
            lambda: deque(maxlen=self.window_size)
        )
        self._previous: dict[tuple[str, str], float] = {}

    def generate(self, event: dict[str, Any]) -> dict[str, Any]:
        required = {"timestamp", "asset_code", "sensor_type", "value", "unit"}
        missing = required - event.keys()
        if missing:
            raise ValueError(f"Missing event fields: {sorted(missing)}")
        key = (str(event["asset_code"]), str(event["sensor_type"]).lower())
        value = float(event["value"])
        history = self._history[key]
        previous = self._previous.get(key, value)
        history.append(value)
        series = pd.Series(history, dtype="float64")
        mean = float(series.mean())
        std = float(series.std(ddof=0))
        z_score = 0.0 if std == 0 else (value - mean) / std
        self._previous[key] = value
        return {
            **event,
            "timestamp": pd.to_datetime(event["timestamp"], utc=True).isoformat(),
            "sensor_type": key[1],
            "value": value,
            "delta": value - previous,
            "rolling_mean": mean,
            "rolling_std": std,
            "rolling_min": float(series.min()),
            "rolling_max": float(series.max()),
            "z_score": float(z_score),
            "history_count": len(history),
        }


def generate_batch_features(frame: pd.DataFrame, window_size: int = 5) -> pd.DataFrame:
    """Generate deterministic time-series features for model training."""
    required = {"timestamp", "asset_code", "sensor_type", "value"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing feature columns: {sorted(missing)}")
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], utc=True)
    data["sensor_type"] = data["sensor_type"].astype(str).str.lower()
    data["value"] = pd.to_numeric(data["value"])
    data = data.sort_values(["asset_code", "sensor_type", "timestamp"]).reset_index(drop=True)
    groups = data.groupby(["asset_code", "sensor_type"], sort=False)["value"]
    data["delta"] = groups.diff().fillna(0.0)
    rolling = groups.rolling(window_size, min_periods=1)
    data["rolling_mean"] = rolling.mean().reset_index(level=[0, 1], drop=True)
    data["rolling_std"] = rolling.std(ddof=0).fillna(0.0).reset_index(level=[0, 1], drop=True)
    data["rolling_min"] = rolling.min().reset_index(level=[0, 1], drop=True)
    data["rolling_max"] = rolling.max().reset_index(level=[0, 1], drop=True)
    data["z_score"] = ((data["value"] - data["rolling_mean"]) / data["rolling_std"].replace(0, float("nan"))).fillna(0.0)
    return data

