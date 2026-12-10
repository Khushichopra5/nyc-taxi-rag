from __future__ import annotations

import json

from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

from pipeline.config import (
    CHECKPOINT_DIR,
    GOLD_DIR,
    KAFKA_BOOTSTRAP,
    KAFKA_TOPIC,
    delta_uri,
)
from pipeline.spark_session import build_spark

SCHEMA = StructType(
    [
        StructField("trip_id", StringType()),
        StructField("pickup_ts", StringType()),
        StructField("dropoff_ts", StringType()),
        StructField("fare_amount", DoubleType()),
        StructField("trip_distance", DoubleType()),
        StructField("pickup_location_id", IntegerType()),
        StructField("payment_type", IntegerType()),
        StructField("total_amount", DoubleType()),
        StructField("zone", StringType()),
        StructField("borough", StringType()),
        StructField("pickup_date", StringType()),
    ]
)


def main() -> None:
    spark = build_spark("nyc-taxi-kafka-stream", master="local[2]")
    target = delta_uri("bronze", "taxi_trips_stream")
    checkpoint = CHECKPOINT_DIR / "kafka_trips"
    checkpoint.mkdir(parents=True, exist_ok=True)
    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", KAFKA_TOPIC)
        .option("startingOffsets", "latest")
        .load()
    )
    parsed = (
        raw.select(F.from_json(F.col("value").cast("string"), SCHEMA).alias("event"))
        .select("event.*")
        .withColumn("pickup_ts", F.to_timestamp("pickup_ts"))
        .withColumn("dropoff_ts", F.to_timestamp("dropoff_ts"))
        .withColumn("stream_ingested_at", F.current_timestamp())
    )

    def write_batch(batch, batch_id: int) -> None:
        batch.write.format("delta").mode("append").save(target)
        count = spark.read.format("delta").load(target).count()
        (GOLD_DIR / "stream_count.json").write_text(
            json.dumps({"batch_id": batch_id, "rows": count}, indent=2)
        )
        print(f"stream batch {batch_id}: {count} total rows")

    query = (
        parsed.writeStream.foreachBatch(write_batch)
        .option("checkpointLocation", str(checkpoint))
        .trigger(processingTime="5 seconds")
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
