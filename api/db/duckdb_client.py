from __future__ import annotations

import threading
from pathlib import Path

import duckdb

from api.config import GOLD_DIR, MAX_SQL_ROWS
from api.rag.tables import ALLOWED_TABLES

_connection: duckdb.DuckDBPyConnection | None = None
_lock = threading.RLock()


def _quote(path: Path) -> str:
    target = path / "*.parquet" if path.is_dir() else path
    return str(target).replace("'", "''")


def _get_connection() -> duckdb.DuckDBPyConnection:
    global _connection
    if _connection is None:
        _connection = duckdb.connect(database=":memory:")
        _connection.execute("SET threads TO 4")
    return _connection


def init_views() -> dict[str, int]:
    counts: dict[str, int] = {}
    with _lock:
        connection = _get_connection()
        for view, filename in ALLOWED_TABLES.items():
            path = GOLD_DIR / filename
            if not path.exists():
                continue
            connection.execute(
                f"CREATE OR REPLACE VIEW {view} AS SELECT * FROM read_parquet('{_quote(path)}')"
            )
            row = connection.execute(f"SELECT count(*) FROM {view}").fetchone()
            counts[view] = int(row[0]) if row else 0
    return counts


def gold_ready() -> bool:
    return (GOLD_DIR / ALLOWED_TABLES["gold_taxi_daily_zone"]).exists()


def max_date() -> str | None:
    with _lock:
        connection = _get_connection()
        init_views()
        if not gold_ready():
            return None
        row = connection.execute("SELECT max(pickup_date) FROM gold_taxi_daily_zone").fetchone()
        return str(row[0]) if row and row[0] else None


def query(sql: str) -> list[dict]:
    with _lock:
        connection = _get_connection()
        init_views()
        frame = connection.execute(sql).fetchdf()
    if len(frame) > MAX_SQL_ROWS:
        frame = frame.head(MAX_SQL_ROWS)
    return frame.where(frame.notna(), None).to_dict("records")
