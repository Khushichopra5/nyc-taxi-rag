from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from pipeline.config import GOLD_DIR, delta_uri, ensure_dirs, local_parquet
from pipeline.spark_session import build_spark


def _money(value: float) -> str:
    return f"${value:,.2f}"


def _pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def build_summaries(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for record in frame.to_dict("records"):
        zone = str(record.get("zone") or "Unknown")
        borough = str(record.get("borough") or "Unknown")
        day = str(record.get("pickup_date"))[:10]
        location_id = int(record.get("pickup_location_id"))
        summary = (
            f"On {day}, {zone} ({borough}) had {int(record['trip_count']):,} yellow-taxi trips, "
            f"average fare {_money(float(record['avg_fare']))}, "
            f"average distance {float(record['avg_distance']):.1f} miles, "
            f"average duration {float(record['avg_duration_min']):.0f} minutes, "
            f"tip rate {_pct(float(record['tip_pct']))}, "
            f"credit-card share {_pct(float(record['credit_card_share']))}, "
            f"airport trips {_pct(float(record['airport_share']))}."
        )
        rows.append(
            {
                "summary_id": f"{day}|{location_id}",
                "table_name": "gold.taxi_daily_zone",
                "row_id": f"{day}|{location_id}",
                "summary": summary,
                "date": day,
                "zone": zone,
                "borough": borough,
                "trip_count": int(record["trip_count"]),
                "avg_fare": float(record["avg_fare"]),
                "avg_distance": float(record["avg_distance"]),
                "avg_duration_min": float(record["avg_duration_min"]),
                "tip_pct": float(record["tip_pct"]),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    ensure_dirs()
    source = local_parquet("taxi_daily_zone")
    if not source.exists():
        raise FileNotFoundError(f"Missing {source}. Run the gold stage first.")
    frame = pd.read_parquet(source)
    summaries = build_summaries(frame)
    summaries.to_parquet(local_parquet("taxi_summaries"), index=False)

    spark = build_spark("nyc-taxi-summaries")
    spark.createDataFrame(summaries).write.format("delta").mode("overwrite").save(
        delta_uri("gold", "taxi_summaries")
    )
    spark.stop()
    print(json.dumps({"stage": "summaries", "rows": len(summaries)}, indent=2))


if __name__ == "__main__":
    main()
