from pathlib import Path

from app.pipeline import preprocess_telemetry


def test_preprocess_sample_dataset() -> None:
    path = Path(__file__).parents[2] / "data" / "sample_transport_telemetry.csv"
    result = preprocess_telemetry(path)

    assert result.input_rows == 18
    assert result.output_rows == 18
    assert result.dropped_rows == 0
    assert result.dataframe["timestamp"].dt.tz is not None
    assert result.dataframe["asset_code"].nunique() == 2
    assert result.outlier_rows >= 1

