from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from great_expectations.dataset import PandasDataset

from pipeline.config import DOCS_DIR, QUALITY_DIR

COLUMNS = [
    "pickup_ts",
    "dropoff_ts",
    "fare_amount",
    "trip_distance",
    "passenger_count",
    "payment_type",
    "pickup_location_id",
    "pickup_date",
    "zone",
    "borough",
]


def run_quality() -> dict:
    source = QUALITY_DIR / "silver_sample.parquet"
    if not source.exists():
        raise FileNotFoundError(f"Missing {source}. Run the silver stage first.")
    frame = pd.read_parquet(source).reindex(columns=COLUMNS)
    dataset = PandasDataset(frame)

    checks = [
        (
            "schema",
            dataset.expect_table_columns_to_match_set(COLUMNS),
            True,
        ),
        (
            "non_null_keys",
            dataset.expect_column_values_to_not_be_null("pickup_ts"),
            True,
        ),
        (
            "fare_range",
            dataset.expect_column_values_to_be_between("fare_amount", min_value=0, max_value=1000),
            True,
        ),
        (
            "distance_range",
            dataset.expect_column_values_to_be_between("trip_distance", min_value=0, max_value=200),
            True,
        ),
        (
            "passenger_range",
            dataset.expect_column_values_to_be_between("passenger_count", min_value=0, max_value=8, mostly=0.99),
            False,
        ),
        (
            "payment_types",
            dataset.expect_column_values_to_be_in_set("payment_type", [1, 2, 3, 4, 5, 6], mostly=0.99),
            False,
        ),
        (
            "row_count",
            dataset.expect_table_row_count_to_be_between(min_value=1000),
            True,
        ),
    ]

    results = []
    for name, result, critical in checks:
        results.append(
            {
                "name": name,
                "success": bool(result.success),
                "critical": critical,
                "result": result.result,
            }
        )

    report = {
        "success": all(item["success"] for item in results if item["critical"]),
        "warnings": [item["name"] for item in results if not item["success"] and not item["critical"]],
        "checks": results,
        "sample_rows": len(frame),
    }
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "ge").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "ge" / "latest.json").write_text(json.dumps(report, indent=2, default=str))
    (DOCS_DIR / "ge" / "index.html").write_text(
        "<html><body><h1>Great Expectations checkpoint</h1><pre>"
        + json.dumps(report, indent=2, default=str)
        + "</pre></body></html>"
    )
    return report


if __name__ == "__main__":
    report = run_quality()
    print(json.dumps(report, indent=2, default=str))
    if not report["success"]:
        raise SystemExit(1)
