# Kafka incremental ingestion — bonus evidence

## What was run

```bash
docker compose --profile streaming up -d kafka kafka-init stream
docker compose --profile streaming run --rm producer
```

- Kafka 3.9 (KRaft, single broker), topic `taxi-trips`.
- Producer replayed **500** sample trips as JSON per run.
- Spark Structured Streaming read the topic and appended to Delta `bronze/taxi_trips_stream`.
- Checkpoint: `data/checkpoints/kafka_trips`.
- After two bounded replays, the checkpointed table count reached **1,000 rows**.

Evidence: [`stream_count.json`](stream_count.json).

## Why this is incremental

The stream uses a durable checkpoint and `startingOffsets=latest`; restarting the stream continues from committed offsets rather than replaying the entire topic. The batch pipeline and the stream table are separate, so re-running the batch does not duplicate streamed events.

## Run the full demo

```bash
make kafka-demo
```

This starts Kafka and the stream, waits for readiness, produces 500 events, waits for the micro-batches, prints the Delta count, and stops the streaming services.
