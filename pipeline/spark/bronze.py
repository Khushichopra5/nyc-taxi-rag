from __future__ import annotations

import json

from pyspark.sql import functions as F

from pipeline.config import RAW_DIR, SAMPLE_LIMIT, delta_uri, ensure_dirs
from pipeline.spark_session import build_spark


def main() -> None:
    ensure_dirs()
    spark = build_spark("nyc-taxi-bronze")
    files = sorted(RAW_DIR.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No Parquet files in {RAW_DIR}. Run `python -m pipeline.download` first.")

    frame = spark.read.parquet(*[str(path) for path in files])
    frame = frame.withColumn("_source_file", F.input_file_name()).withColumn("_ingested_at", F.current_timestamp())
    if SAMPLE_LIMIT > 0:
        frame = frame.limit(SAMPLE_LIMIT)
    frame.write.format("delta").mode("overwrite").save(delta_uri("bronze", "yellow_trips"))

    zones = (
        spark.read.option("header", True)
        .csv(str(RAW_DIR / "taxi_zone_lookup.csv"))
        .withColumnRenamed("LocationID", "location_id")
        .withColumnRenamed("Borough", "borough")
        .withColumnRenamed("Zone", "zone")
        .withColumnRenamed("service_zone", "service_zone")
    )
    zones.write.format("delta").mode("overwrite").save(delta_uri("bronze", "zones"))

    count = spark.read.format("delta").load(delta_uri("bronze", "yellow_trips")).count()
    print(json.dumps({"stage": "bronze", "rows": count, "files": [path.name for path in files]}, indent=2))
    spark.stop()


if __name__ == "__main__":
    main()
