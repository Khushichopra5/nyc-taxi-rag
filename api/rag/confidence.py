from __future__ import annotations


def confidence(hits: list[dict], sql_success: bool, source_count: int) -> float:
    top = max((float(hit.get("score", 0)) for hit in hits), default=0.0)
    vector = max(0.0, min(1.0, top))
    score = 0.4 * vector + 0.3 * (1.0 if sql_success else 0.0) + 0.3 * (1.0 if source_count else 0.0)
    return round(max(0.05, min(0.95, score)), 2)
