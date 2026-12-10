#!/usr/bin/env bash
set -euo pipefail

COMPOSE=${COMPOSE:-docker compose}

echo "Starting Kafka + stream..."
$COMPOSE --profile streaming up -d --build kafka kafka-init stream

echo "Waiting for the stream to start..."
sleep 20

echo "Producing events..."
$COMPOSE --profile streaming run --rm --build producer

echo "Waiting for the stream to flush..."
sleep 15

echo "Counting stream rows..."
$COMPOSE run --rm --build pipeline python -m pipeline.spark.stream_count

echo "Stream count file:"
cat data/gold/stream_count.json 2>/dev/null || true

echo "Stopping stream and Kafka..."
$COMPOSE --profile streaming stop stream kafka
