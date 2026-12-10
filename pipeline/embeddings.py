from __future__ import annotations

import json
import uuid

import pandas as pd
from qdrant_client import QdrantClient
from qdrant_client.http import models
from sentence_transformers import SentenceTransformer

from pipeline.config import (
    EMBEDDING_MODEL,
    QDRANT_COLLECTION,
    QDRANT_RECREATE,
    QDRANT_URL,
    ensure_dirs,
    local_parquet,
)


def main() -> None:
    ensure_dirs()
    source = local_parquet("taxi_summaries")
    if not source.exists():
        raise FileNotFoundError(f"Missing {source}. Run the summaries stage first.")
    frame = pd.read_parquet(source)
    if frame.empty:
        raise RuntimeError("No summaries to embed.")

    model = SentenceTransformer(EMBEDDING_MODEL)
    vectors = model.encode(
        frame["summary"].tolist(),
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=True,
    )

    client = QdrantClient(url=QDRANT_URL)
    exists = client.collection_exists(QDRANT_COLLECTION)
    if exists and QDRANT_RECREATE:
        client.delete_collection(QDRANT_COLLECTION)
        exists = False
    if not exists:
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE),
        )

    points = []
    for index, record in enumerate(frame.to_dict("records")):
        payload = {
            "summary_id": str(record["summary_id"]),
            "table_name": str(record["table_name"]),
            "row_id": str(record["row_id"]),
            "summary": str(record["summary"]),
            "date": str(record["date"]),
            "zone": str(record["zone"]),
            "borough": str(record["borough"]),
            "trip_count": int(record["trip_count"]),
            "avg_fare": float(record["avg_fare"]),
            "avg_distance": float(record["avg_distance"]),
            "avg_duration_min": float(record["avg_duration_min"]),
            "tip_pct": float(record["tip_pct"]),
        }
        points.append(
            models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, str(record["summary_id"]))),
                vector=vectors[index].tolist(),
                payload=payload,
            )
        )

    for start in range(0, len(points), 128):
        client.upsert(collection_name=QDRANT_COLLECTION, points=points[start : start + 128])

    count = client.count(collection_name=QDRANT_COLLECTION, exact=True).count
    print(json.dumps({"stage": "embeddings", "points": count, "collection": QDRANT_COLLECTION}, indent=2))


if __name__ == "__main__":
    main()
