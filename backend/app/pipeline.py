from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, Sensor, TelemetryReading


REQUIRED_COLUMNS = {"timestamp", "asset_code", "sensor_type", "value", "unit"}


@dataclass(frozen=True)
class PreprocessResult:
    dataframe: pd.DataFrame
    input_rows: int
    output_rows: int
    dropped_rows: int
    outlier_rows: int


def preprocess_telemetry(path: str | Path) -> PreprocessResult:
    """Load and normalize telemetry without silently hiding bad records."""
    frame = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    input_rows = len(frame)
    frame = frame.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
    frame["asset_code"] = frame["asset_code"].astype("string").str.strip()
    frame["sensor_type"] = (
        frame["sensor_type"].astype("string").str.strip().str.lower().str.replace(" ", "_", regex=False)
    )
    frame["unit"] = frame["unit"].astype("string").str.strip().str.lower()
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    if "quality_code" not in frame:
        frame["quality_code"] = "valid"
    frame["quality_code"] = frame["quality_code"].fillna("valid").astype("string").str.lower()

    frame = frame.dropna(subset=["timestamp", "asset_code", "sensor_type", "value", "unit"])
    frame = frame[frame["asset_code"] != ""]
    frame = frame.drop_duplicates(subset=["timestamp", "asset_code", "sensor_type"], keep="last")
    frame = frame.sort_values(["asset_code", "sensor_type", "timestamp"]).reset_index(drop=True)

    # Preserve outliers for failure detection while marking them for downstream rules.
    def mark_outliers(group: pd.Series) -> pd.Series:
        q1, q3 = group.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr == 0:
            return pd.Series(False, index=group.index)
        return (group < q1 - 1.5 * iqr) | (group > q3 + 1.5 * iqr)

    frame["is_outlier"] = frame.groupby(["asset_code", "sensor_type"], group_keys=False)["value"].transform(mark_outliers)
    return PreprocessResult(
        dataframe=frame,
        input_rows=input_rows,
        output_rows=len(frame),
        dropped_rows=input_rows - len(frame),
        outlier_rows=int(frame["is_outlier"].sum()),
    )


def persist_telemetry(db: Session, result: PreprocessResult, source: str = "dataset") -> int:
    """Upsert assets/sensors and insert normalized telemetry rows."""
    frame = result.dataframe
    asset_ids: dict[str, UUID] = {}
    sensor_ids: dict[tuple[str, str], UUID] = {}

    for asset_code in frame["asset_code"].unique():
        asset = db.scalar(select(Asset).where(Asset.asset_code == str(asset_code)))
        if asset is None:
            asset = Asset(asset_code=str(asset_code), asset_type="vehicle", name=str(asset_code), criticality=3)
            db.add(asset)
            db.flush()
        asset_ids[str(asset_code)] = asset.id

    for (asset_code, sensor_type), group in frame.groupby(["asset_code", "sensor_type"]):
        sensor_code = f"{asset_code}:{sensor_type}"
        sensor = db.scalar(select(Sensor).where(Sensor.sensor_code == sensor_code))
        if sensor is None:
            sensor = Sensor(
                asset_id=asset_ids[str(asset_code)],
                sensor_code=sensor_code,
                sensor_type=str(sensor_type),
                unit=str(group.iloc[0]["unit"]),
            )
            db.add(sensor)
            db.flush()
        sensor_ids[(str(asset_code), str(sensor_type))] = sensor.id

    rows = [
        TelemetryReading(
            timestamp=row.timestamp.to_pydatetime(),
            asset_id=asset_ids[str(row.asset_code)],
            sensor_id=sensor_ids[(str(row.asset_code), str(row.sensor_type))],
            value=float(row.value),
            unit=str(row.unit),
            quality_code=str(row.quality_code),
            is_outlier=bool(row.is_outlier),
            source=source,
        )
        for row in frame.itertuples(index=False)
    ]
    db.add_all(rows)
    db.commit()
    return len(rows)

