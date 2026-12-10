from __future__ import annotations

import time
from typing import Any

from api.db.duckdb_client import max_date, query
from api.rag.confidence import confidence
from api.rag.llm import ask_ollama, fallback_answer
from api.rag.planner import plan_sql
from api.rag.retriever import search
from api.rag.sql_guard import SqlGuardError, guard_sql


def _sources(rows: list[dict], plan_label: str | None, hits: list[dict]) -> list[dict]:
    sources: list[dict] = []
    if plan_label:
        sources.append(
            {
                "table": "gold.taxi_daily_zone",
                "row_id": f"aggregate:{plan_label}",
                "summary": f"SQL aggregate over gold.taxi_daily_zone ({plan_label})",
            }
        )
    result_zones = {str(row.get("zone")) for row in rows if row.get("zone")}
    for hit in hits:
        payload = hit.get("payload", {})
        if result_zones and payload.get("zone") not in result_zones:
            continue
        sources.append(
            {
                "table": str(payload.get("table_name", "gold.taxi_daily_zone")),
                "row_id": str(payload.get("row_id", "")),
                "summary": str(payload.get("summary", "")),
            }
        )
    unique = []
    seen = set()
    for source in sources:
        key = (source["table"], source["row_id"])
        if key not in seen:
            seen.add(key)
            unique.append(source)
    return unique[:7]


def answer_question(question: str, top_k: int = 5) -> dict[str, Any]:
    started = time.perf_counter()
    anchor = max_date()
    plan = plan_sql(question, anchor)
    sql: str | None = None
    rows: list[dict] = []
    if plan:
        try:
            sql = guard_sql(plan.sql)
            rows = query(sql)
        except (SqlGuardError, Exception):
            sql = None
            rows = []

    if plan and sql is not None and not rows:
        source = {
            "table": "gold.taxi_daily_zone",
            "row_id": f"aggregate:{plan.label}",
            "summary": f"No matching gold rows for {plan.label}",
        }
        return {
            "answer": "No matching records were found in the gold tables for that period.",
            "sources": [source],
            "confidence": 0.15,
            "sql": sql,
            "rows": [],
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }

    hits = search(question, top_k)
    sources = _sources(rows, plan.label if plan else None, hits)
    context = {
        "dataset_max_date": anchor,
        "sql": sql,
        "rows": rows[:20],
        "summaries": [
            {
                "source": f"{hit.get('payload', {}).get('table_name')}:{hit.get('payload', {}).get('row_id')}",
                "summary": hit.get("payload", {}).get("summary"),
            }
            for hit in hits
        ],
        "available_sources": [f"{source['table']}:{source['row_id']}" for source in sources],
    }
    generated = ask_ollama(question, context)
    answer = generated["answer"] if generated else fallback_answer(rows, hits)

    return {
        "answer": answer,
        "sources": sources,
        "confidence": confidence(hits, sql is not None, len(sources)),
        "sql": sql,
        "rows": rows,
        "latency_ms": int((time.perf_counter() - started) * 1000),
    }
