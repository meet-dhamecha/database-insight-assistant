"""
Online Database Speed Optimization Service

This module provides fast access to online databases through:
1. JSON Export - Lightweight metadata cache
2. SQLite Mirror - Full local copy for fast queries
3. Smart Caching - Redis + file-based caching

These optimizations reduce query latency from seconds to milliseconds.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from decimal import Decimal
from contextlib import contextmanager

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# Thread-safe locks for concurrent access
_mirror_locks: Dict[str, threading.Lock] = {}
_lock_manager = threading.Lock()


def get_mirror_lock(datastore_id: str) -> threading.Lock:
    """Get or create a thread-safe lock for a specific datastore."""
    with _lock_manager:
        if datastore_id not in _mirror_locks:
            _mirror_locks[datastore_id] = threading.Lock()
        return _mirror_locks[datastore_id]


# ============================================================================
# PATHS & CONFIGURATION
# ============================================================================

def get_cache_dir() -> Path:
    """Get the cache directory for online database mirrors."""
    cache_dir = Path(settings.MEDIA_ROOT) / "online_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def get_json_cache_path(datastore_id: str) -> Path:
    """Get the JSON cache file path for a datastore."""
    return get_cache_dir() / f"{datastore_id}_metadata.json"


def get_sqlite_mirror_path(datastore_id: str) -> Path:
    """Get the SQLite mirror file path for a datastore."""
    return get_cache_dir() / f"{datastore_id}_mirror.sqlite"


def get_cache_info_path(datastore_id: str) -> Path:
    """Get the cache info file path for a datastore."""
    return get_cache_dir() / f"{datastore_id}_cache_info.json"


# ============================================================================
# JSON EXPORT (Lightweight Metadata Cache)
# ============================================================================

def export_datastore_to_json(datastore, force_refresh: bool = False) -> Dict[str, Any]:
    """
    Export online database metadata to JSON for fast AI context building.
    
    This creates a lightweight snapshot of:
    - Table names and schemas
    - Row counts
    - Sample rows (for AI context)
    - Column statistics
    
    Args:
        datastore: DataStore model instance
        force_refresh: If True, ignore cached version
    
    Returns:
        Dict with exported metadata
    """
    from .db_connection import (
        parse_connection_string,
        list_tables,
        get_table_schema,
        get_table_rows,
    )
    
    cache_path = get_json_cache_path(str(datastore.id))
    
    # Check if cached version exists and is fresh (< 1 hour old)
    if not force_refresh and cache_path.exists():
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                cached = json.load(f)
            
            cached_time = datetime.fromisoformat(cached.get('exported_at', '2000-01-01'))
            if datetime.now() - cached_time < timedelta(hours=1):
                logger.info(f"Using cached JSON export for datastore {datastore.id}")
                return cached
        except Exception as e:
            logger.warning(f"Failed to load cached JSON: {e}")
    
    logger.info(f"Generating fresh JSON export for datastore {datastore.id}")
    
    try:
        config = parse_connection_string(datastore.connection_string)
        tables = list_tables(config, str(datastore.id))
        
        export = {
            "datastore_id": str(datastore.id),
            "datastore_name": datastore.name,
            "db_type": datastore.db_type,
            "exported_at": datetime.now().isoformat(),
            "host": config.get('host', ''),
            "database": config.get('database', ''),
            "total_tables": len(tables),
            "tables": []
        }
        
        total_rows = 0
        
        for table in tables:
            table_name = table['table_name']
            
            try:
                # Get schema
                columns = get_table_schema(config, table_name, str(datastore.id))
                
                # Get sample rows (limit to 5 for lightweight cache)
                sample_result = get_table_rows(
                    config, table_name, limit=5, datastore_id=str(datastore.id)
                )
                sample_rows = _make_json_serializable(sample_result.get('rows', []))
                
                row_count = table.get('row_count', 0)
                total_rows += row_count
                
                table_data = {
                    "table_name": table_name,
                    "schema": table.get('schema', 'public'),
                    "row_count": row_count,
                    "columns": columns,
                    "sample_rows": sample_rows,
                    "column_summary": _generate_column_summary(columns),
                }
                export["tables"].append(table_data)
                
            except Exception as e:
                logger.warning(f"Failed to export table {table_name}: {e}")
                export["tables"].append({
                    "table_name": table_name,
                    "error": str(e),
                })
        
        export["total_rows"] = total_rows
        
        # Save to cache file
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(export, f, indent=2, default=str)
            logger.info(f"JSON export saved to {cache_path}")
        except Exception as e:
            logger.warning(f"Failed to save JSON cache: {e}")
        
        return export
        
    except Exception as e:
        logger.exception(f"Failed to export datastore {datastore.id} to JSON")
        raise


def _generate_column_summary(columns: List[Dict]) -> str:
    """Generate a human-readable column summary for AI context."""
    if not columns:
        return "No columns"
    
    summaries = []
    for col in columns:
        name = col.get('name', 'unknown')
        col_type = col.get('type', 'unknown')
        nullable = 'NULL' if col.get('nullable') else 'NOT NULL'
        summaries.append(f"{name} ({col_type}, {nullable})")
    
    return ", ".join(summaries)


def _make_json_serializable(obj: Any) -> Any:
    """Convert non-JSON-serializable objects to serializable format."""
    if isinstance(obj, (datetime,)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, bytes):
        return obj.decode('utf-8', errors='replace')
    if isinstance(obj, dict):
        return {k: _make_json_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_json_serializable(item) for item in obj]
    return obj


# ============================================================================
# SQLITE MIRROR (Full Local Copy)
# ============================================================================

def create_sqlite_mirror(
    datastore,
    tables: Optional[List[str]] = None,
    row_limit: int = 50000,
    force_refresh: bool = False
) -> Path:
    """
    Create a local SQLite mirror of an online database.
    
    This provides very fast query access by copying data locally.
    
    Args:
        datastore: DataStore model instance
        tables: Specific tables to mirror (None = all tables)
        row_limit: Max rows to copy per table (for large databases)
        force_refresh: If True, recreate the mirror
    
    Returns:
        Path to the SQLite mirror file
    """
    from .db_connection import (
        parse_connection_string,
        list_tables,
        get_table_schema,
        get_table_rows,
    )
    
    mirror_path = get_sqlite_mirror_path(str(datastore.id))
    info_path = get_cache_info_path(str(datastore.id))
    
    # Check if mirror exists and is fresh
    if not force_refresh and mirror_path.exists() and info_path.exists():
        try:
            with open(info_path, 'r') as f:
                cache_info = json.load(f)
            
            created_time = datetime.fromisoformat(cache_info.get('created_at', '2000-01-01'))
            # Mirror is valid for 4 hours
            if datetime.now() - created_time < timedelta(hours=4):
                logger.info(f"Using existing SQLite mirror for datastore {datastore.id}")
                return mirror_path
        except Exception as e:
            logger.warning(f"Failed to check cache info: {e}")
    
    # Use lock to prevent concurrent mirror creation
    lock = get_mirror_lock(str(datastore.id))
    
    with lock:
        # Double-check after acquiring lock
        if not force_refresh and mirror_path.exists():
            return mirror_path
        
        logger.info(f"Creating SQLite mirror for datastore {datastore.id}")
        
        try:
            config = parse_connection_string(datastore.connection_string)
            all_tables = list_tables(config, str(datastore.id))
            
            # Filter tables if specified
            if tables:
                all_tables = [t for t in all_tables if t['table_name'] in tables]
            
            # Remove old mirror
            if mirror_path.exists():
                mirror_path.unlink()
            
            # Create new SQLite database
            conn = sqlite3.connect(mirror_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            
            mirror_info = {
                "datastore_id": str(datastore.id),
                "created_at": datetime.now().isoformat(),
                "db_type": datastore.db_type,
                "tables_mirrored": [],
                "total_rows": 0,
            }
            
            for table_info in all_tables:
                table_name = table_info['table_name']
                
                try:
                    # Get schema and data
                    columns = get_table_schema(config, table_name, str(datastore.id))
                    
                    if not columns:
                        logger.warning(f"No columns found for table {table_name}")
                        continue
                    
                    # Create table in SQLite
                    create_sql = _generate_create_table_sql(table_name, columns)
                    conn.execute(create_sql)
                    
                    # Fetch and insert data in batches
                    offset = 0
                    batch_size = 1000
                    rows_inserted = 0
                    
                    while rows_inserted < row_limit:
                        batch = get_table_rows(
                            config, table_name,
                            limit=min(batch_size, row_limit - rows_inserted),
                            offset=offset,
                            datastore_id=str(datastore.id)
                        )
                        
                        rows = batch.get('rows', [])
                        if not rows:
                            break
                        
                        # Insert rows
                        col_names = [c['name'] for c in columns]
                        placeholders = ", ".join(["?" for _ in col_names])
                        insert_sql = f"INSERT INTO \"{table_name}\" ({', '.join(col_names)}) VALUES ({placeholders})"
                        
                        for row in rows:
                            values = [_convert_value_for_sqlite(row.get(col)) for col in col_names]
                            try:
                                conn.execute(insert_sql, values)
                            except Exception as e:
                                logger.warning(f"Failed to insert row in {table_name}: {e}")
                        
                        rows_inserted += len(rows)
                        offset += batch_size
                        
                        if not batch.get('pagination', {}).get('has_more', False):
                            break
                    
                    conn.commit()
                    
                    mirror_info["tables_mirrored"].append({
                        "name": table_name,
                        "rows": rows_inserted,
                    })
                    mirror_info["total_rows"] += rows_inserted
                    
                    logger.info(f"Mirrored table {table_name}: {rows_inserted} rows")
                    
                except Exception as e:
                    logger.exception(f"Failed to mirror table {table_name}")
                    mirror_info["tables_mirrored"].append({
                        "name": table_name,
                        "error": str(e),
                    })
            
            conn.close()
            
            # Save cache info
            with open(info_path, 'w') as f:
                json.dump(mirror_info, f, indent=2)
            
            logger.info(f"SQLite mirror created: {mirror_path} ({mirror_info['total_rows']} total rows)")
            
            return mirror_path
            
        except Exception as e:
            logger.exception(f"Failed to create SQLite mirror for datastore {datastore.id}")
            # Clean up partial mirror
            if mirror_path.exists():
                try:
                    mirror_path.unlink()
                except:
                    pass
            raise


def _generate_create_table_sql(table_name: str, columns: List[Dict]) -> str:
    """Generate SQLite CREATE TABLE statement from column schema."""
    
    # Map common types to SQLite types
    type_map = {
        'INTEGER': 'INTEGER',
        'INT': 'INTEGER',
        'BIGINT': 'INTEGER',
        'SMALLINT': 'INTEGER',
        'SERIAL': 'INTEGER',
        'BIGSERIAL': 'INTEGER',
        'VARCHAR': 'TEXT',
        'CHAR': 'TEXT',
        'TEXT': 'TEXT',
        'CHARACTER VARYING': 'TEXT',
        'DECIMAL': 'REAL',
        'NUMERIC': 'REAL',
        'FLOAT': 'REAL',
        'DOUBLE': 'REAL',
        'REAL': 'REAL',
        'BOOLEAN': 'INTEGER',
        'BOOL': 'INTEGER',
        'DATE': 'TEXT',
        'TIMESTAMP': 'TEXT',
        'DATETIME': 'TEXT',
        'TIME': 'TEXT',
        'JSON': 'TEXT',
        'JSONB': 'TEXT',
        'UUID': 'TEXT',
        'BLOB': 'BLOB',
        'BYTEA': 'BLOB',
    }
    
    col_defs = []
    for col in columns:
        name = col.get('name', 'unknown')
        col_type = col.get('type', 'TEXT').upper()
        
        # Extract base type (e.g., VARCHAR(255) -> VARCHAR)
        base_type = col_type.split('(')[0].strip()
        sqlite_type = type_map.get(base_type, 'TEXT')
        
        nullable = "" if col.get('nullable', True) else " NOT NULL"
        col_defs.append(f'"{name}" {sqlite_type}{nullable}')
    
    return f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'


def _convert_value_for_sqlite(value: Any) -> Any:
    """Convert a value to be SQLite-compatible."""
    if value is None:
        return None
    if isinstance(value, (int, float, str)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (datetime,)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return str(value)


# ============================================================================
# SMART QUERY WITH MIRROR FALLBACK
# ============================================================================

@contextmanager
def get_fast_connection(datastore):
    """
    Get the fastest available connection for a datastore.
    
    Priority:
    1. SQLite mirror (if exists and fresh)
    2. Online database (with caching)
    
    This is a context manager that yields a connection object.
    """
    mirror_path = get_sqlite_mirror_path(str(datastore.id))
    
    if mirror_path.exists():
        # Check if mirror is fresh
        info_path = get_cache_info_path(str(datastore.id))
        if info_path.exists():
            try:
                with open(info_path, 'r') as f:
                    cache_info = json.load(f)
                
                created_time = datetime.fromisoformat(cache_info.get('created_at', '2000-01-01'))
                if datetime.now() - created_time < timedelta(hours=4):
                    # Use SQLite mirror
                    conn = sqlite3.connect(mirror_path)
                    conn.row_factory = sqlite3.Row
                    try:
                        yield {'type': 'sqlite', 'connection': conn, 'is_mirror': True}
                    finally:
                        conn.close()
                    return
            except Exception as e:
                logger.warning(f"Mirror check failed, falling back to online: {e}")
    
    # Fall back to online connection
    from .db_connection import parse_connection_string, get_connection
    
    config = parse_connection_string(datastore.connection_string)
    with get_connection(config) as conn:
        yield {'type': datastore.db_type, 'connection': conn, 'is_mirror': False}


def execute_fast_query(datastore, query: str, limit: int = 1000) -> Dict[str, Any]:
    """
    Execute a query using the fastest available method.
    
    Tries SQLite mirror first, falls back to online database.
    
    Args:
        datastore: DataStore model instance
        query: SQL query to execute
        limit: Maximum rows to return
    
    Returns:
        Dict with 'rows', 'columns', 'row_count', 'source'
    """
    mirror_path = get_sqlite_mirror_path(str(datastore.id))
    
    # Try SQLite mirror first
    if mirror_path.exists():
        info_path = get_cache_info_path(str(datastore.id))
        if info_path.exists():
            try:
                with open(info_path, 'r') as f:
                    cache_info = json.load(f)
                
                created_time = datetime.fromisoformat(cache_info.get('created_at', '2000-01-01'))
                if datetime.now() - created_time < timedelta(hours=4):
                    return _execute_query_sqlite(mirror_path, query, limit)
            except Exception as e:
                logger.warning(f"Mirror query failed, falling back to online: {e}")
    
    # Fall back to online database
    from .db_connection import parse_connection_string, execute_query
    
    config = parse_connection_string(datastore.connection_string)
    result = execute_query(config, query, limit, str(datastore.id))
    result['source'] = 'online'
    return result


def _execute_query_sqlite(mirror_path: Path, query: str, limit: int) -> Dict[str, Any]:
    """Execute a query on the SQLite mirror."""
    import time
    start_time = time.time()
    
    conn = sqlite3.connect(mirror_path)
    conn.row_factory = sqlite3.Row
    
    try:
        # Add LIMIT if not present
        query_upper = query.strip().upper()
        if 'LIMIT' not in query_upper:
            query = f"{query} LIMIT {limit}"
        
        cursor = conn.execute(query)
        rows = [dict(row) for row in cursor.fetchall()]
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        
        elapsed = time.time() - start_time
        logger.info(f"SQLite mirror query executed in {elapsed:.3f}s, returned {len(rows)} rows")
        
        return {
            'rows': rows,
            'columns': columns,
            'row_count': len(rows),
            'source': 'sqlite_mirror',
            'query_time_ms': int(elapsed * 1000),
        }
        
    finally:
        conn.close()


# ============================================================================
# CACHE MANAGEMENT
# ============================================================================

def invalidate_datastore_cache(datastore_id: str):
    """
    Invalidate all cached data for a datastore.
    
    Call this after DML operations to ensure fresh data.
    """
    from .db_connection import invalidate_cache
    
    # Invalidate Redis cache
    try:
        invalidate_cache(datastore_id)
    except Exception as e:
        logger.warning(f"Failed to invalidate Redis cache: {e}")
    
    # Delete JSON cache
    json_path = get_json_cache_path(datastore_id)
    if json_path.exists():
        try:
            json_path.unlink()
            logger.info(f"Deleted JSON cache for {datastore_id}")
        except Exception as e:
            logger.warning(f"Failed to delete JSON cache: {e}")
    
    # Mark SQLite mirror as stale (but don't delete - might still be useful)
    info_path = get_cache_info_path(datastore_id)
    if info_path.exists():
        try:
            with open(info_path, 'r') as f:
                info = json.load(f)
            info['stale'] = True
            info['stale_at'] = datetime.now().isoformat()
            with open(info_path, 'w') as f:
                json.dump(info, f)
            logger.info(f"Marked SQLite mirror as stale for {datastore_id}")
        except Exception as e:
            logger.warning(f"Failed to mark mirror as stale: {e}")


def get_cache_status(datastore_id: str) -> Dict[str, Any]:
    """
    Get the current cache status for a datastore.
    
    Returns info about JSON cache, SQLite mirror, and Redis cache.
    """
    status = {
        'datastore_id': datastore_id,
        'json_cache': {'exists': False},
        'sqlite_mirror': {'exists': False},
        'redis_cache': {'available': False},
    }
    
    # Check JSON cache
    json_path = get_json_cache_path(datastore_id)
    if json_path.exists():
        try:
            with open(json_path, 'r') as f:
                data = json.load(f)
            status['json_cache'] = {
                'exists': True,
                'exported_at': data.get('exported_at'),
                'file_size_kb': json_path.stat().st_size // 1024,
                'table_count': len(data.get('tables', [])),
            }
        except:
            pass
    
    # Check SQLite mirror
    mirror_path = get_sqlite_mirror_path(datastore_id)
    info_path = get_cache_info_path(datastore_id)
    if mirror_path.exists():
        status['sqlite_mirror']['exists'] = True
        status['sqlite_mirror']['file_size_mb'] = mirror_path.stat().st_size // (1024 * 1024)
        
        if info_path.exists():
            try:
                with open(info_path, 'r') as f:
                    info = json.load(f)
                status['sqlite_mirror']['created_at'] = info.get('created_at')
                status['sqlite_mirror']['total_rows'] = info.get('total_rows', 0)
                status['sqlite_mirror']['stale'] = info.get('stale', False)
                status['sqlite_mirror']['tables_mirrored'] = len(info.get('tables_mirrored', []))
            except:
                pass
    
    # Check Redis
    try:
        from django.core.cache import cache
        test_key = f"online_db:{datastore_id}:test"
        cache.set(test_key, "test", timeout=10)
        if cache.get(test_key) == "test":
            status['redis_cache']['available'] = True
            cache.delete(test_key)
    except:
        pass
    
    return status


def cleanup_stale_caches(max_age_hours: int = 24):
    """
    Clean up stale cache files older than max_age_hours.
    
    Run this periodically to free up disk space.
    """
    cache_dir = get_cache_dir()
    cutoff = datetime.now() - timedelta(hours=max_age_hours)
    
    cleaned = 0
    
    for file_path in cache_dir.glob("*"):
        if file_path.is_file():
            try:
                mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if mtime < cutoff:
                    file_path.unlink()
                    cleaned += 1
                    logger.info(f"Cleaned up stale cache file: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to clean up {file_path}: {e}")
    
    return cleaned


# ============================================================================
# BACKGROUND SYNC (Optional)
# ============================================================================

def schedule_mirror_refresh(datastore, delay_seconds: int = 0):
    """
    Schedule a background mirror refresh.
    
    This allows the mirror to be updated without blocking the request.
    """
    import threading
    
    def refresh_task():
        try:
            create_sqlite_mirror(datastore, force_refresh=True)
            export_datastore_to_json(datastore, force_refresh=True)
        except Exception as e:
            logger.exception(f"Background mirror refresh failed: {e}")
    
    if delay_seconds > 0:
        timer = threading.Timer(delay_seconds, refresh_task)
        timer.daemon = True
        timer.start()
    else:
        thread = threading.Thread(target=refresh_task, daemon=True)
        thread.start()
