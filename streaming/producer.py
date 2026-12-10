from __future__ import annotations

import json
import time

import pandas as pd
from kafka import KafkaProducer

from pipeline.config import KAFKA_BOOTSTRAP, KAFKA_COUNT, KAFKA_RATE, KAFKA_TOPIC, QUALITY_DIR

COLUMNS = [
    "trip_id",
    "pickup_ts",
    "dropoff_ts",
    "fare_amount",
    "trip_distance",
    "pickup_location_id",
    "payment_type",
    "total_amount",
    "zone",
    "borough",
    "pickup_date",
]


def main() -> None:
    source = QUALITY_DIR / "silver_sample.parquet"
    if not source.exists():
        raise FileNotFoundError(f"Missing {source}. Run the silver stage first.")
    frame = pd.read_parquet(source)
    frame = frame[[column for column in COLUMNS if column in frame.columns]].head(KAFKA_COUNT)
    if frame.empty:
        raise RuntimeError("No sample rows available for Kafka.")

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP,
        value_serializer=lambda value: json.dumps(value, default=str).encode("utf-8"),
        linger_ms=10,
    )
    delay = 1.0 / max(KAFKA_RATE, 1)
    for record in frame.to_dict("records"):
        producer.send(KAFKA_TOPIC, value=record)
        time.sleep(delay)
    producer.flush()
    print(json.dumps({"stage": "kafka_producer", "topic": KAFKA_TOPIC, "events": len(frame)}, indent=2))


if __name__ == "__main__":
    main()
