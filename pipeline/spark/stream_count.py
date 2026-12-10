from __future__ import annotations

import json

from pipeline.config import GOLD_DIR, delta_uri
from pipeline.spark_session import build_spark


def main() -> None:
    spark = build_spark("nyc-taxi-stream-count")
    target = delta_uri("bronze", "taxi_trips_stream")
    try:
        count = spark.read.format("delta").load(target).count()
    except Exception:
        count = 0
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    (GOLD_DIR / "stream_count.json").write_text(json.dumps({"rows": count}, indent=2))
    print(json.dumps({"stage": "stream_count", "rows": count}, indent=2))
    spark.stop()


if __name__ == "__main__":
    main()
