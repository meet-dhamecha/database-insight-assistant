from __future__ import annotations

import re
import sqlite3
import time
import logging
from pathlib import Path
from typing import List, Sequence

logger = logging.getLogger(__name__)

# Allow all DML operations including cross-database operations
ALLOWED_STATEMENTS = {
    "SELECT",
    "UPDATE",
    "INSERT",
    "DELETE",
    "CREATE TABLE",
    "DROP TABLE",
    "ALTER TABLE",
    "WITH",
    "ATTACH",  # Allow ATTACH DATABASE for cross-database operations
    "DETACH",  # Allow DETACH DATABASE
    "PRAGMA",  # Allow PRAGMA for database configuration
}

# Minimal restrictions - only block SQL comments
PROHIBITED_PATTERNS = [
    re.compile(r"--"),  # Block SQL comments
]


class UnsafeSQLError(ValueError):
    pass


def validate_sql(sql: str) -> None:
    """Validate SQL with minimal restrictions - allows all DML operations."""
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
    """Execute SQL statements with full DML support including cross-database operations."""
    results: List[dict] = []
    
    # Use timeout and WAL mode for better concurrency
    # Increased timeout to 60s to handle heavy contention
    conn = sqlite3.connect(db_path, timeout=60.0)
    
    try:
        conn.row_factory = sqlite3.Row
        
        # Enable WAL mode and optimize synchronization
        # WAL allows readers to not block writers
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")  # Faster and less locking
        
        # Set busy timeout for handling locks (60 seconds)
        conn.execute("PRAGMA busy_timeout=60000")
        
        cursor = conn.cursor()
        
        for index, sql in enumerate(statements):
            sql_clean = sql.strip()
            if not sql_clean:
                continue
            
            validate_sql(sql_clean)
            
            # Retry logic for locked database
            max_retries = 5  # Increased retries
            retry_delay = 1  # seconds
            
            for attempt in range(max_retries):
                try:
                    cursor.execute(sql_clean)
                    break  # Success, exit retry loop
                except sqlite3.OperationalError as e:
                    is_locked = "locked" in str(e).lower()
                    if is_locked and attempt < max_retries - 1:
                        # Database is locked, wait and retry
                        logger.warning(f"Database locked, retrying in {retry_delay}s (Attempt {attempt+1}/{max_retries})")
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        logger.error(f"SQL Execution failed: {e}")
                        raise  # Re-raise if not a lock error or max retries reached
            
            if fetch_last and index == len(statements) - 1:
                rows = [dict(row) for row in cursor.fetchall()]
            else:
                rows = []
        
        conn.commit()  # Commit all changes
        
        if fetch_last:
            results = rows
            
    finally:
        conn.close()
    
    return results
