from __future__ import annotations

import json

from pyspark.sql import DataFrame, functions as F

from pipeline.config import GOLD_DIR, delta_uri, local_parquet
from pipeline.spark_session import build_spark


def _write_both(frame: DataFrame, name: str) -> None:
    frame.write.format("delta").mode("overwrite").save(delta_uri("gold", name))
    frame.coalesce(1).write.mode("overwrite").parquet(str(local_parquet(name)))


def main() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    spark = build_spark("nyc-taxi-gold")
    silver = spark.read.format("delta").load(delta_uri("silver", "yellow_trips"))

    daily_zone = (
        silver.groupBy("pickup_date", "pickup_location_id", "zone", "borough", "service_zone")
        .agg(
            F.count("*").alias("trip_count"),
            F.round(F.avg("fare_amount"), 2).alias("avg_fare"),
            F.round(F.avg("total_amount"), 2).alias("avg_total"),
            F.round(F.avg("trip_distance"), 2).alias("avg_distance"),
            F.round(F.avg("trip_duration_min"), 2).alias("avg_duration_min"),
            F.round(F.avg("speed_mph"), 2).alias("avg_speed_mph"),
            F.round(
                F.when(
                    F.sum("fare_amount") > 0,
                    F.sum("tip_amount") / F.sum("fare_amount"),
                ).otherwise(0),
                4,
            ).alias("tip_pct"),
            F.round(
                F.sum(F.when(F.col("payment_type") == 1, 1).otherwise(0)) / F.count("*"),
                4,
            ).alias("credit_card_share"),
            F.sum(F.when(F.col("is_airport_trip"), 1).otherwise(0)).alias("airport_trip_count"),
        )
        .withColumn("airport_share", F.round(F.col("airport_trip_count") / F.col("trip_count"), 4))
    )

    daily_borough = (
        silver.groupBy("pickup_date", "borough")
        .agg(
            F.count("*").alias("trip_count"),
            F.round(F.avg("fare_amount"), 2).alias("avg_fare"),
            F.round(F.avg("total_amount"), 2).alias("avg_total"),
            F.round(F.avg("trip_distance"), 2).alias("avg_distance"),
            F.round(F.avg("trip_duration_min"), 2).alias("avg_duration_min"),
            F.round(
                F.when(F.sum("fare_amount") > 0, F.sum("tip_amount") / F.sum("fare_amount")).otherwise(0),
                4,
            ).alias("tip_pct"),
            F.round(
                F.sum(F.when(F.col("is_airport_trip"), 1).otherwise(0)) / F.count("*"),
                4,
            ).alias("airport_share"),
        )
    )

    hourly = (
        silver.groupBy("pickup_date", "pickup_hour", "pickup_location_id", "zone", "borough")
        .agg(
            F.count("*").alias("trip_count"),
            F.round(F.avg("fare_amount"), 2).alias("avg_fare"),
            F.round(F.avg("trip_duration_min"), 2).alias("avg_duration_min"),
        )
    )

    _write_both(daily_zone, "taxi_daily_zone")
    _write_both(daily_borough, "taxi_daily_borough")
    _write_both(hourly, "taxi_hourly")

    counts = {
        "gold.taxi_daily_zone": daily_zone.count(),
        "gold.taxi_daily_borough": daily_borough.count(),
        "gold.taxi_hourly": hourly.count(),
    }
    print(json.dumps({"stage": "gold", "rows": counts}, indent=2))
    spark.stop()


if __name__ == "__main__":
    main()
