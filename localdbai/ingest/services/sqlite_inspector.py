from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, List


@contextmanager
def sqlite_connection(db_path: Path) -> Iterable[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        yield conn
    finally:
        conn.close()


def list_tables(conn: sqlite3.Connection) -> List[str]:
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    return [row[0] for row in cursor.fetchall()]


def fetch_table_schema(conn: sqlite3.Connection, table_name: str) -> Dict[str, Any]:
    cursor = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type IN ('table','view') AND name = ?",
        (table_name,),
    )
    row = cursor.fetchone()
    schema_sql = row[0] if row else ""

    column_cursor = conn.execute(f"PRAGMA table_info('{table_name}')")
    columns = [dict(column) for column in column_cursor.fetchall()]

    index_cursor = conn.execute(f"PRAGMA index_list('{table_name}')")
    indexes = [dict(index) for index in index_cursor.fetchall()]

    return {
        "table": table_name,
        "schema_sql": schema_sql,
        "columns": columns,
        "indexes": indexes,
    }


def count_rows(conn: sqlite3.Connection, table_name: str) -> int:
    cursor = conn.execute(f"SELECT COUNT(*) AS count FROM '{table_name}'")
    row = cursor.fetchone()
    return row["count"] if row else 0


def sample_rows(
    conn: sqlite3.Connection, table_name: str, limit: int = 5, order_by: str | None = None
) -> List[Dict[str, Any]]:
    order_clause = f" ORDER BY {order_by}" if order_by else ""
    sql = f"SELECT * FROM '{table_name}'{order_clause} LIMIT {limit}"
    cursor = conn.execute(sql)
    return [dict(row) for row in cursor.fetchall()]


def describe_database(conn: sqlite3.Connection) -> Dict[str, Any]:
    tables = list_tables(conn)
    profiles = []
    total_rows = 0
    for name in tables:
        schema = fetch_table_schema(conn, name)
        rows = count_rows(conn, name)
        total_rows += rows
        profile = {
            "table_name": name,
            "row_count": rows,
            "schema_sql": schema["schema_sql"],
            "columns": schema["columns"],
            "indexes": schema["indexes"],
        }
        profiles.append(profile)
    return {
        "table_count": len(tables),
        "total_rows": total_rows,
        "tables": profiles,
    }


def execute_safe_sql(
    conn: sqlite3.Connection,
    sql: str,
    params: tuple | Dict[str, Any] | None = None,
    fetch: bool = True,
) -> Dict[str, Any]:
    cursor = conn.execute(sql, params or ())
    if fetch:
        rows = [dict(row) for row in cursor.fetchall()]
    else:
        rows = []
    affected = cursor.rowcount
    conn.commit()
    return {"rows": rows, "rowcount": affected}

