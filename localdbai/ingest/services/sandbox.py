from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import List, Sequence

ALLOWED_STATEMENTS = {
    "SELECT",
    "UPDATE",
    "INSERT",
    "DELETE",
    "CREATE TABLE",
    "DROP TABLE",
    "ALTER TABLE",
    "WITH",
}

PROHIBITED_PATTERNS = [
    re.compile(r"ATTACH\s+DATABASE", re.IGNORECASE),
    re.compile(r"PRAGMA\s", re.IGNORECASE),
    re.compile(r"COPY\s", re.IGNORECASE),
    re.compile(r"--"),
]


class UnsafeSQLError(ValueError):
    pass


def validate_sql(sql: str) -> None:
    statements = [stmt.strip() for stmt in sql.split(";") if stmt.strip()]
    for statement in statements:
        upper = statement.upper()
        if not any(upper.startswith(prefix) for prefix in ALLOWED_STATEMENTS):
            raise UnsafeSQLError(f"SQL statement not permitted: {statement[:80]}")
        for pattern in PROHIBITED_PATTERNS:
            if pattern.search(statement):
                raise UnsafeSQLError("SQL contains prohibited pattern")


def execute_statements(
    db_path: Path, statements: Sequence[str], fetch_last: bool = True
) -> List[dict]:
    results: List[dict] = []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        for index, sql in enumerate(statements):
            sql_clean = sql.strip()
            if not sql_clean:
                continue
            validate_sql(sql_clean)
            cursor.execute(sql_clean)
            if fetch_last and index == len(statements) - 1:
                rows = [dict(row) for row in cursor.fetchall()]
            else:
                rows = []
        conn.commit()
        if fetch_last:
            results = rows
    return results

