from __future__ import annotations

from functools import lru_cache

from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer

from api.config import EMBEDDING_MODEL, QDRANT_COLLECTION, QDRANT_URL


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def _client() -> QdrantClient:
    return QdrantClient(url=QDRANT_URL)


def search(question: str, top_k: int) -> list[dict]:
    try:
        if not _client().collection_exists(QDRANT_COLLECTION):
            return []
        vector = _model().encode([question], normalize_embeddings=True)[0].tolist()
        hits = _client().search(
            collection_name=QDRANT_COLLECTION,
            query_vector=vector,
            limit=top_k,
            with_payload=True,
        )
    except Exception:
        return []
    return [
        {
            "score": float(hit.score),
            "payload": hit.payload or {},
        }
        for hit in hits
    ]
