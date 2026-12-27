from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Asset, Sensor, TelemetryReading
from app.pipeline import persist_telemetry, preprocess_telemetry


def test_persist_preprocessed_telemetry() -> None:
    dataset = Path(__file__).parents[2] / "data" / "sample_transport_telemetry.csv"
    result = preprocess_telemetry(dataset)
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        inserted = persist_telemetry(db, result, source="test")
        assert inserted == 18
        assert len(db.scalars(select(Asset)).all()) == 2
        assert len(db.scalars(select(Sensor)).all()) == 3
        assert len(db.scalars(select(TelemetryReading)).all()) == 18

