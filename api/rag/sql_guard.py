from __future__ import annotations

import re

import sqlglot
from sqlglot import exp

from api.config import MAX_SQL_ROWS
from api.rag.tables import ALLOWED_TABLES


class SqlGuardError(ValueError):
    pass


def guard_sql(sql: str) -> str:
    sql = sql.strip().rstrip(";").strip()
    if not sql:
        raise SqlGuardError("SQL is empty.")
    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except Exception as error:
        raise SqlGuardError(f"Could not parse SQL: {error}") from error
    if len(statements) != 1:
        raise SqlGuardError("Only one SQL statement is allowed.")
    statement = statements[0]
    if not isinstance(statement, (exp.Select, exp.Union)):
        raise SqlGuardError("Only SELECT queries are allowed.")
    for table in statement.find_all(exp.Table):
        name = table.name
        if name not in ALLOWED_TABLES:
            raise SqlGuardError(f"Table is not allowed: {name}")
    protected = statement.sql(dialect="duckdb")
    if not re.search(r"\blimit\b", protected, flags=re.IGNORECASE):
        protected = f"{protected} LIMIT {MAX_SQL_ROWS}"
    return protected
