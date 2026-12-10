from __future__ import annotations

import requests

from api.config import LLM_MODEL, MINIO_ENDPOINT, OLLAMA_URL, QDRANT_COLLECTION, QDRANT_URL
from api.db.duckdb_client import init_views
from qdrant_client import QdrantClient


def health() -> dict:
    checks: dict[str, object] = {}
    try:
        counts = init_views()
        checks["duckdb"] = {"ok": bool(counts), "tables": counts}
    except Exception as error:
        checks["duckdb"] = {"ok": False, "error": str(error)}

    try:
        client = QdrantClient(url=QDRANT_URL, timeout=3)
        points = client.count(collection_name=QDRANT_COLLECTION, exact=True).count if client.collection_exists(QDRANT_COLLECTION) else 0
        checks["qdrant"] = {"ok": points > 0, "points": points}
    except Exception as error:
        checks["qdrant"] = {"ok": False, "error": str(error)}

    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        response.raise_for_status()
        names = [item.get("name", "") for item in response.json().get("models", [])]
        checks["ollama"] = {"ok": any(name.startswith(LLM_MODEL.split(":")[0]) for name in names), "models": names}
    except Exception as error:
        checks["ollama"] = {"ok": False, "error": str(error)}

    if MINIO_ENDPOINT:
        try:
            response = requests.get(f"{MINIO_ENDPOINT}/minio/health/live", timeout=3)
            checks["minio"] = {"ok": response.ok, "status": response.status_code}
        except Exception as error:
            checks["minio"] = {"ok": False, "error": str(error)}
    else:
        checks["minio"] = {"ok": True, "optional": True, "mode": "local-delta"}

    critical = bool(checks["duckdb"].get("ok")) and bool(checks["qdrant"].get("ok"))
    return {
        "ok": critical,
        "degraded": not bool(checks["ollama"].get("ok")),
        "checks": checks,
        "version": "1.0.0",
    }
