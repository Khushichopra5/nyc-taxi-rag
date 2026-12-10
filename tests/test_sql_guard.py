import pytest

from api.rag.sql_guard import SqlGuardError, guard_sql


def test_select_is_allowed_and_limited():
    sql = "SELECT zone, SUM(trip_count) AS trips FROM gold_taxi_daily_zone GROUP BY zone"
    guarded = guard_sql(sql)
    assert "gold_taxi_daily_zone" in guarded
    assert "LIMIT 200" in guarded


def test_dml_is_rejected():
    with pytest.raises(SqlGuardError):
        guard_sql("DELETE FROM gold_taxi_daily_zone")


def test_unknown_table_is_rejected():
    with pytest.raises(SqlGuardError):
        guard_sql("SELECT * FROM secret_table")


def test_multiple_statements_are_rejected():
    with pytest.raises(SqlGuardError):
        guard_sql("SELECT 1; SELECT 2")
