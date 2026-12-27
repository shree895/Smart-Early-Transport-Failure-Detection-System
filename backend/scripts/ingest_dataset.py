from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.db import SessionLocal
from app.pipeline import persist_telemetry, preprocess_telemetry


def main() -> None:
    parser = argparse.ArgumentParser(description="Preprocess and ingest transport telemetry CSV data")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--processed-output", type=Path)
    parser.add_argument("--stats-output", type=Path)
    parser.add_argument("--skip-db", action="store_true", help="Only preprocess and export; do not write to the database")
    args = parser.parse_args()

    result = preprocess_telemetry(args.dataset)
    if args.processed_output:
        args.processed_output.parent.mkdir(parents=True, exist_ok=True)
        result.dataframe.to_csv(args.processed_output, index=False)
    if args.stats_output:
        args.stats_output.parent.mkdir(parents=True, exist_ok=True)
        args.stats_output.write_text(json.dumps({
            "input_rows": result.input_rows,
            "output_rows": result.output_rows,
            "dropped_rows": result.dropped_rows,
            "outlier_rows": result.outlier_rows,
        }, indent=2), encoding="utf-8")

    inserted = 0
    if not args.skip_db:
        with SessionLocal() as db:
            inserted = persist_telemetry(db, result)
    print(json.dumps({"inserted_rows": inserted, "outlier_rows": result.outlier_rows}))


if __name__ == "__main__":
    main()

