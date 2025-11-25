from __future__ import annotations

import re
import sqlite3
import time
import logging
from pathlib import Path
from typing import List, Sequence

logger = logging.getLogger(__name__)

# Allow all DML operations including cross-database operations
# ALLOWED_STATEMENTS = {
#     "SELECT",
#     "UPDATE",
#     "INSERT",
#     "DELETE",
#     "CREATE TABLE",
#     "DROP TABLE",
#     "ALTER TABLE",
#     "WITH",
#     "ATTACH",  # Allow ATTACH DATABASE for cross-database operations
#     "DETACH",  # Allow DETACH DATABASE
#     "PRAGMA",  # Allow PRAGMA for database configuration
# }

ALLOWED_STATEMENTS = {
    # Data Query Language (DQL)
    "SELECT",
    "WITH",          # Common Table Expressions

    # Data Manipulation Language (DML)
    "INSERT",
    "UPDATE",
    "DELETE",
    "MERGE",         # Standard SQL upsert/update command

    # Data Definition Language (DDL)
    "CREATE DATABASE",
    "ALTER DATABASE",
    "DROP DATABASE",    
    "CREATE SCHEMA",
    "ALTER SCHEMA",
    "DROP SCHEMA",
    "CREATE TABLE",
    "ALTER TABLE",
    "DROP TABLE",
    "TRUNCATE TABLE", # Faster than DELETE, often considered DDL
    "RENAME TABLE",   # Vendor specific (MySQL)
    "CREATE VIEW",
    "ALTER VIEW",
    "DROP VIEW",
    "CREATE INDEX",
    "DROP INDEX",
    "CREATE PROCEDURE",
    "ALTER PROCEDURE",
    "DROP PROCEDURE",
    "CREATE FUNCTION",
    "DROP FUNCTION",
    "CREATE TRIGGER",
    "DROP TRIGGER",
    "COMMENT",        # Used to add comments to schema objects
    "ANALYZE",        # PostgreSQL/SQLite for statistics
    "VACUUM",         # PostgreSQL/SQLite for maintenance

    # Transaction Control Language (TCL)
    "BEGIN",
    "BEGIN TRANSACTION",
    "START TRANSACTION",
    "COMMIT",
    "ROLLBACK",
    "SAVEPOINT",
    "RELEASE SAVEPOINT",
    "SET TRANSACTION",

    # Data Control Language (DCL)
    "GRANT",
    "REVOKE",
    "DENY",

    # Session/Utility/Vendor-Specific Commands
    "ATTACH",        # SQLite
    "DETACH",        # SQLite
    "PRAGMA",        # SQLite/PostgreSQL
    "EXPLAIN",       # For query analysis
    "DESCRIBE",      # Vendor specific (MySQL/Oracle 'DESC')
    "SHOW",          # Vendor specific (MySQL/PostgreSQL)
    "USE",           # Vendor specific (MySQL/SQL Server)
    "SET",           # For session variables
    "CALL",          # Execute a stored procedure
    "BACKUP",        # Vendor specific (SQL Server)
    "RESTORE",       # Vendor specific (SQL Server)
    "KILL",          # Vendor specific (MySQL)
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
    # Use isolation_level=None for autocommit mode to reduce lock duration
    conn = sqlite3.connect(db_path, timeout=60.0, isolation_level=None)
    
    try:
        conn.row_factory = sqlite3.Row
        
        # Enable WAL mode and optimize synchronization
        # WAL allows readers to not block writers
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")  # Faster and less locking
        
        # Set busy timeout for handling locks (60 seconds)
        conn.execute("PRAGMA busy_timeout=60000")
        
        # Track attached databases to enable WAL on them too
        attached_dbs = []
        
        cursor = conn.cursor()
        
        for index, sql in enumerate(statements):
            sql_clean = sql.strip()
            if not sql_clean:
                continue
            
            validate_sql(sql_clean)
            
            # Check if this is an ATTACH DATABASE statement
            is_attach = sql_clean.upper().startswith("ATTACH")
            
            # Retry logic for locked database
            max_retries = 5  # Increased retries
            retry_delay = 1  # seconds
            
            for attempt in range(max_retries):
                try:
                    cursor.execute(sql_clean)
                    
                    # If we just attached a database, enable WAL mode on it
                    if is_attach:
                        # Extract the alias name from ATTACH DATABASE 'path' AS alias
                        import re
                        match = re.search(r'AS\s+(\w+)', sql_clean, re.IGNORECASE)
                        if match:
                            db_alias = match.group(1)
                            attached_dbs.append(db_alias)
                            try:
                                # Enable WAL mode on the attached database
                                cursor.execute(f"PRAGMA {db_alias}.journal_mode=WAL")
                                cursor.execute(f"PRAGMA {db_alias}.synchronous=NORMAL")
                                logger.info(f"Enabled WAL mode on attached database: {db_alias}")
                            except Exception as e:
                                logger.warning(f"Could not enable WAL on {db_alias}: {e}")
                    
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
        
        # Note: No explicit commit needed with isolation_level=None (autocommit mode)
        
        if fetch_last:
            results = rows
            
    finally:
        conn.close()
    
    return results
