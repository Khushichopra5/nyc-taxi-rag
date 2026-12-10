from __future__ import annotations

import json

from pyspark.sql import DataFrame, functions as F

from pipeline.config import QUALITY_DIR, RAW_DIR, SAMPLE_LIMIT, delta_uri, ensure_dirs
from pipeline.spark_session import build_spark


def _pick(frame: DataFrame, *names: str):
    for name in names:
        if name in frame.columns:
            return F.col(name)
    return F.lit(None)


def main() -> None:
    ensure_dirs()
    spark = build_spark("nyc-taxi-silver")
    bronze = spark.read.format("delta").load(delta_uri("bronze", "yellow_trips"))
    zones = (
        spark.read.format("delta")
        .load(delta_uri("bronze", "zones"))
        .select(
            F.col("location_id").cast("int").alias("pickup_location_id"),
            F.col("borough"),
            F.col("zone"),
            F.col("service_zone"),
        )
    )

    pickup_ts = F.to_timestamp(F.col("tpep_pickup_datetime"))
    dropoff_ts = F.to_timestamp(F.col("tpep_dropoff_datetime"))

    frame = (
        bronze.select(
            F.col("VendorID").cast("int").alias("vendor_id"),
            pickup_ts.alias("pickup_ts"),
            dropoff_ts.alias("dropoff_ts"),
            F.col("passenger_count").cast("double").alias("passenger_count"),
            F.col("trip_distance").cast("double").alias("trip_distance"),
            F.col("RatecodeID").cast("int").alias("rate_code_id"),
            F.col("store_and_fwd_flag"),
            F.col("PULocationID").cast("int").alias("pickup_location_id"),
            F.col("DOLocationID").cast("int").alias("dropoff_location_id"),
            F.when(
                F.col("payment_type").cast("int").between(1, 6),
                F.col("payment_type").cast("int"),
            ).otherwise(5).alias("payment_type"),
            F.col("fare_amount").cast("double").alias("fare_amount"),
            F.col("extra").cast("double").alias("extra"),
            F.col("mta_tax").cast("double").alias("mta_tax"),
            F.col("tip_amount").cast("double").alias("tip_amount"),
            F.col("tolls_amount").cast("double").alias("tolls_amount"),
            F.col("improvement_surcharge").cast("double").alias("improvement_surcharge"),
            F.col("total_amount").cast("double").alias("total_amount"),
            F.col("congestion_surcharge").cast("double").alias("congestion_surcharge"),
            _pick(bronze, "Airport_fee", "airport_fee").cast("double").alias("airport_fee"),
            F.col("_source_file"),
        )
        .withColumn("pickup_date", F.to_date("pickup_ts"))
        .withColumn("pickup_hour", F.hour("pickup_ts"))
        .withColumn(
            "trip_duration_min",
            (F.unix_timestamp("dropoff_ts") - F.unix_timestamp("pickup_ts")) / F.lit(60.0),
        )
        .withColumn(
            "speed_mph",
            F.when(
                F.col("trip_duration_min") > 0,
                F.col("trip_distance") / (F.col("trip_duration_min") / F.lit(60.0)),
            ).otherwise(F.lit(None)),
        )
        .join(zones, on="pickup_location_id", how="left")
        .withColumn(
            "is_airport_trip",
            F.col("zone").isin("JFK Airport", "LaGuardia Airport", "Newark Airport"),
        )
        .withColumn(
            "trip_id",
            F.sha2(
                F.concat_ws(
                    "|",
                    F.col("vendor_id").cast("string"),
                    F.col("pickup_ts").cast("string"),
                    F.col("dropoff_ts").cast("string"),
                    F.col("pickup_location_id").cast("string"),
                    F.col("dropoff_location_id").cast("string"),
                    F.col("fare_amount").cast("string"),
                    F.col("total_amount").cast("string"),
                ),
                256,
            ),
        )
    )

    valid = (
        F.col("pickup_ts").isNotNull()
        & F.col("dropoff_ts").isNotNull()
        & F.col("pickup_date").isNotNull()
        & F.col("trip_duration_min").between(1, 1440)
        & F.col("fare_amount").between(0, 1000)
        & (F.col("total_amount") >= 0)
        & F.col("trip_distance").between(0, 200)
        & F.col("pickup_location_id").between(1, 265)
        & (F.col("passenger_count").isNull() | F.col("passenger_count").between(0, 8))
    )
    cleaned = (
        frame.filter(valid)
        .dropDuplicates(["trip_id"])
        .withColumn("borough", F.coalesce(F.col("borough"), F.lit("Unknown")))
        .withColumn("zone", F.coalesce(F.col("zone"), F.lit("Unknown")))
        .withColumn("service_zone", F.coalesce(F.col("service_zone"), F.lit("Unknown")))
    )

    silver_target = delta_uri("silver", "yellow_trips")
    cleaned.write.format("delta").mode("overwrite").partitionBy("pickup_date").save(silver_target)

    sample = cleaned.limit(100_000).toPandas()
    sample.to_parquet(QUALITY_DIR / "silver_sample.parquet", index=False)

    total = cleaned.count()
    print(
        json.dumps(
            {
                "stage": "silver",
                "rows": total,
                "sample_rows": len(sample),
                "partitions": cleaned.select("pickup_date").distinct().count(),
                "target": silver_target,
            },
            indent=2,
        )
    )
    spark.stop()


if __name__ == "__main__":
    main()
