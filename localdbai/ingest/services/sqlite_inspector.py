from __future__ import annotations

import base64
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
    
    # Extract foreign key relationships - CRITICAL for LLM to understand table relationships
    fk_cursor = conn.execute(f"PRAGMA foreign_key_list('{table_name}')")
    foreign_keys = []
    for fk in fk_cursor.fetchall():
        foreign_keys.append({
            "id": fk[0],
            "seq": fk[1],
            "table": fk[2],  # Referenced table
            "from": fk[3],   # Column in this table
            "to": fk[4],     # Column in referenced table
            "on_update": fk[5],
            "on_delete": fk[6],
            "match": fk[7],
        })

    return {
        "table": table_name,
        "schema_sql": schema_sql,
        "columns": columns,
        "indexes": indexes,
        "foreign_keys": foreign_keys,  # Added for relationship understanding
    }


def count_rows(conn: sqlite3.Connection, table_name: str) -> int:
    cursor = conn.execute(f"SELECT COUNT(*) AS count FROM '{table_name}'")
    row = cursor.fetchone()
    return row["count"] if row else 0


def _serialize_row(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert a SQLite row to a dictionary, encoding binary data as base64."""
    result = {}
    for key in row.keys():
        value = row[key]
        if isinstance(value, bytes):
            # Encode binary data as base64 with a marker
            result[key] = {
                "_type": "binary",
                "_base64": base64.b64encode(value).decode('ascii'),
                "_size": len(value)
            }
        else:
            result[key] = value
    return result


def sample_rows(
    conn: sqlite3.Connection, table_name: str, limit: int = 5, order_by: str | None = None
) -> List[Dict[str, Any]]:
    order_clause = f" ORDER BY {order_by}" if order_by else ""
    sql = f"SELECT * FROM '{table_name}'{order_clause} LIMIT {limit}"
    cursor = conn.execute(sql)
    return [_serialize_row(row) for row in cursor.fetchall()]


def fetch_table_rows(
    conn: sqlite3.Connection,
    table_name: str,
    limit: int | None = None,
    offset: int = 0,
    order_by: str | None = None,
) -> List[Dict[str, Any]]:
    order_clause = f" ORDER BY {order_by}" if order_by else ""
    sql = f"SELECT * FROM '{table_name}'{order_clause}"
    params: List[Any] = []
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
        if offset:
            sql += " OFFSET ?"
            params.append(offset)
    elif offset:
        sql += " LIMIT -1 OFFSET ?"
        params.append(offset)
    cursor = conn.execute(sql, params)
    return [_serialize_row(row) for row in cursor.fetchall()]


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
            "foreign_keys": schema.get("foreign_keys", []),  # Include FK relationships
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
        rows = [_serialize_row(row) for row in cursor.fetchall()]
    else:
        rows = []
    affected = cursor.rowcount
    conn.commit()
    return {"rows": rows, "rowcount": affected}

