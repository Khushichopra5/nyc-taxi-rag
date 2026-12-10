from __future__ import annotations

import os
from pathlib import Path


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


DATA_DIR = Path(os.getenv("DATA_DIR", str(Path.cwd() / "data"))).resolve()
RAW_DIR = DATA_DIR / "raw"
QUALITY_DIR = DATA_DIR / "quality"
GOLD_DIR = DATA_DIR / "gold"
DELTA_LOCAL_DIR = DATA_DIR / "delta"
CHECKPOINT_DIR = DATA_DIR / "checkpoints"
DOCS_DIR = Path(os.getenv("DOCS_DIR", str(Path.cwd() / "docs"))).resolve()

TLC_MONTHS = [month.strip() for month in os.getenv("TLC_MONTHS", "2024-01,2024-02,2024-03").split(",") if month.strip()]
SAMPLE_LIMIT = _int("SAMPLE_LIMIT", 0)
SPARK_MASTER = os.getenv("SPARK_MASTER", "local[*]")
SPARK_JARS = os.getenv("SPARK_JARS", "")
USE_LOCAL_DELTA = os.getenv("USE_LOCAL_DELTA", "1") == "1"

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "")
MINIO_ENDPOINT_HOST = MINIO_ENDPOINT.replace("http://", "").replace("https://", "").rstrip("/")
MINIO_ACCESS_KEY = os.getenv("MINIO_ROOT_USER", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "lakehouse")

QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "taxi_summaries")
QDRANT_RECREATE = os.getenv("QDRANT_RECREATE", "0") == "1"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "taxi-trips")
KAFKA_RATE = _int("KAFKA_RATE", 25)
KAFKA_COUNT = _int("KAFKA_COUNT", 500)


def ensure_dirs() -> None:
    for directory in (RAW_DIR, QUALITY_DIR, GOLD_DIR, DELTA_LOCAL_DIR, CHECKPOINT_DIR, DOCS_DIR / "ge"):
        directory.mkdir(parents=True, exist_ok=True)


def delta_uri(layer: str, table: str) -> str:
    if USE_LOCAL_DELTA:
        return str(DELTA_LOCAL_DIR / layer / table)
    return f"s3a://{MINIO_BUCKET}/{layer}/{table}"


def local_parquet(name: str) -> Path:
    return GOLD_DIR / f"{name}.parquet"
