"""
Database Connection Service

Handles connections to multiple database types:
- PostgreSQL
- MySQL
- Microsoft SQL Server
- SQLite (local/remote)

Features:
- Connection pooling
- Native query execution (no conversion)
- Server-side pagination
- Redis caching for schema/metadata
"""

from __future__ import annotations

import hashlib
import logging
import re
from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional, Tuple
from urllib.parse import urlparse, parse_qs, unquote

from django.conf import settings

logger = logging.getLogger(__name__)

# Try to import database drivers
try:
    import psycopg2
    import psycopg2.extras
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False
    logger.warning("psycopg2 not installed - PostgreSQL support disabled")

try:
    import pymysql
    PYMYSQL_AVAILABLE = True
except ImportError:
    PYMYSQL_AVAILABLE = False
    logger.warning("PyMySQL not installed - MySQL support disabled")

try:
    import pyodbc
    PYODBC_AVAILABLE = True
except ImportError:
    PYODBC_AVAILABLE = False
    logger.warning("pyodbc not installed - SQL Server support disabled")

try:
    from django.core.cache import cache
    CACHE_AVAILABLE = True
except Exception:
    CACHE_AVAILABLE = False


class DatabaseConnectionError(Exception):
    """Custom exception for database connection errors."""
    pass


class UnsupportedDatabaseError(Exception):
    """Exception for unsupported database types."""
    pass


# =============================================================================
# JSON SERIALIZATION HELPERS
# =============================================================================
from datetime import datetime as dt_datetime, date as dt_date, time as dt_time
from decimal import Decimal as DecimalType

def _serialize_value(val):
    """Convert non-JSON-serializable values to strings."""
    if val is None:
        return None
    if isinstance(val, (dt_datetime, dt_date, dt_time)):
        return val.isoformat()
    if isinstance(val, DecimalType):
        return float(val)
    if isinstance(val, bytes):
        try:
            return val.decode('utf-8', errors='replace')
        except Exception:
            return str(val)
    if isinstance(val, (dict, list)):
        return val  # Already JSON-compatible
    return val

def _serialize_row(row: dict) -> dict:
    """Serialize all values in a row to JSON-safe types."""
    return {k: _serialize_value(v) for k, v in row.items()}


def parse_connection_string(connection_string: str) -> Dict[str, Any]:
    """
    Parse various connection string formats.
    
    Supported formats:
    - postgresql://user:pass@host:port/database
    - mysql://user:pass@host:port/database
    - mssql://user:pass@host:port/database
    - Server=host;Database=db;User Id=user;Password=pass;
    - sqlite:///path/to/file.db
    """
    connection_string = connection_string.strip()
    
    # Handle SQLAlchemy-style URLs
    if '://' in connection_string:
        parsed = urlparse(connection_string)
        scheme = parsed.scheme.lower()
        
        # Normalize scheme names
        scheme_map = {
            'postgres': 'postgresql',
            'postgresql': 'postgresql',
            'mysql': 'mysql',
            'mysql+pymysql': 'mysql',
            'mssql': 'mssql',
            'mssql+pyodbc': 'mssql',
            'sqlite': 'sqlite',
        }
        
        db_type = scheme_map.get(scheme)
        if not db_type:
            raise UnsupportedDatabaseError(f"Unsupported database scheme: {scheme}")
        
        # Handle SQLite specially
        if db_type == 'sqlite':
            return {
                'db_type': 'sqlite',
                'path': parsed.path,
            }
        
        # Parse query parameters
        query_params = parse_qs(parsed.query)
        
        return {
            'db_type': db_type,
            'host': parsed.hostname or 'localhost',
            'port': parsed.port or _get_default_port(db_type),
            'database': parsed.path.lstrip('/') if parsed.path else '',
            'username': unquote(parsed.username) if parsed.username else '',
            'password': unquote(parsed.password) if parsed.password else '',
            'ssl': 'ssl' in query_params or 'sslmode' in query_params,
        }
    
    # Handle SQL Server connection string format
    if 'Server=' in connection_string or 'Data Source=' in connection_string:
        params = {}
        for part in connection_string.split(';'):
            if '=' in part:
                key, value = part.split('=', 1)
                params[key.strip().lower()] = value.strip()
        
        server = params.get('server') or params.get('data source', 'localhost')
        
        # Check if this is a named instance (contains backslash like SERVER\INSTANCE)
        # Named instances use dynamic ports, so we shouldn't append a port
        is_named_instance = '\\' in server
        
        # Check if port is explicitly specified in the server string (e.g., SERVER,1433)
        explicit_port = None
        if ',' in server:
            server_parts = server.rsplit(',', 1)
            server = server_parts[0]
            try:
                explicit_port = int(server_parts[1])
            except ValueError:
                pass
        
        return {
            'db_type': 'mssql',
            'host': server,
            'port': explicit_port or int(params.get('port', 1433)),
            'database': params.get('database') or params.get('initial catalog', ''),
            'username': params.get('user id') or params.get('uid', ''),
            'password': params.get('password') or params.get('pwd', ''),
            'ssl': params.get('encrypt', '').lower() == 'true',
            'trust_server_certificate': params.get('trustservercertificate', '').lower() == 'true',
            'is_named_instance': is_named_instance,
        }
    
    raise ValueError(f"Unable to parse connection string format")


def _get_default_port(db_type: str) -> int:
    """Get default port for database type."""
    ports = {
        'postgresql': 5432,
        'mysql': 3306,
        'mssql': 1433,
    }
    return ports.get(db_type, 5432)


def test_connection(connection_string: str) -> Tuple[bool, str]:
    """
    Test if a connection string is valid.
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        config = parse_connection_string(connection_string)
        db_type = config['db_type']
        
        with get_connection(config) as conn:
            # Execute a simple query to verify connection
            if db_type == 'postgresql':
                with conn.cursor() as cursor:
                    cursor.execute("SELECT 1")
            elif db_type == 'mysql':
                with conn.cursor() as cursor:
                    cursor.execute("SELECT 1")
            elif db_type == 'mssql':
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.close()
        
        return True, "Connection successful"
        
    except Exception as e:
        logger.exception(f"Connection test failed")
        return False, str(e)


@contextmanager
def get_connection(config: Dict[str, Any]) -> Generator:
    """
    Get a database connection based on configuration.
    
    Args:
        config: Dictionary with db_type, host, port, database, username, password
    
    Yields:
        Database connection object
    """
    db_type = config['db_type']
    conn = None
    
    try:
        if db_type == 'postgresql':
            if not PSYCOPG2_AVAILABLE:
                raise UnsupportedDatabaseError("PostgreSQL driver (psycopg2) not installed")
            
            conn = psycopg2.connect(
                host=config['host'],
                port=config['port'],
                database=config['database'],
                user=config['username'],
                password=config['password'],
                connect_timeout=10,
            )
            conn.set_session(readonly=True)  # Read-only for safety
            
        elif db_type == 'mysql':
            if not PYMYSQL_AVAILABLE:
                raise UnsupportedDatabaseError("MySQL driver (PyMySQL) not installed")
            
            conn = pymysql.connect(
                host=config['host'],
                port=config['port'],
                database=config['database'],
                user=config['username'],
                password=config['password'],
                connect_timeout=10,
                cursorclass=pymysql.cursors.DictCursor,
            )
            
        elif db_type == 'mssql':
            if not PYODBC_AVAILABLE:
                raise UnsupportedDatabaseError("SQL Server driver (pyodbc) not installed")
            
            # Handle named instances (SERVER\INSTANCE) vs regular connections
            is_named_instance = config.get('is_named_instance', False)
            if is_named_instance:
                # Named instances use SQL Server Browser to resolve port
                server_part = config['host']
            else:
                # Regular connection with explicit port
                server_part = f"{config['host']},{config['port']}"
            
            conn_str = (
                f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                f"SERVER={server_part};"
                f"DATABASE={config['database']};"
                f"UID={config['username']};"
                f"PWD={config['password']};"
                f"Connection Timeout=30;"
                f"TrustServerCertificate=yes;"
            )
            conn = pyodbc.connect(conn_str, timeout=30)
            
        else:
            raise UnsupportedDatabaseError(f"Unsupported database type: {db_type}")
        
        yield conn
        
    except Exception as e:
        logger.exception(f"Database connection error for {db_type}")
        raise DatabaseConnectionError(f"Failed to connect to {db_type}: {str(e)}")
        
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@contextmanager
def get_connection_writable(config: Dict[str, Any]) -> Generator:
    """
    Get a database connection with WRITE permissions.
    
    WARNING: This allows DML operations (INSERT, UPDATE, DELETE).
    Use with caution!
    
    Args:
        config: Dictionary with db_type, host, port, database, username, password
    
    Yields:
        Database connection object with write capabilities
    """
    db_type = config['db_type']
    conn = None
    
    try:
        if db_type == 'postgresql':
            if not PSYCOPG2_AVAILABLE:
                raise UnsupportedDatabaseError("PostgreSQL driver (psycopg2) not installed")
            
            conn = psycopg2.connect(
                host=config['host'],
                port=config['port'],
                database=config['database'],
                user=config['username'],
                password=config['password'],
                connect_timeout=10,
            )
            # NOTE: No readonly=True here - allows writes
            conn.autocommit = False  # Explicit transaction control
            
        elif db_type == 'mysql':
            if not PYMYSQL_AVAILABLE:
                raise UnsupportedDatabaseError("MySQL driver (PyMySQL) not installed")
            
            conn = pymysql.connect(
                host=config['host'],
                port=config['port'],
                database=config['database'],
                user=config['username'],
                password=config['password'],
                connect_timeout=10,
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False,  # Explicit transaction control
            )
            
        elif db_type == 'mssql':
            if not PYODBC_AVAILABLE:
                raise UnsupportedDatabaseError("SQL Server driver (pyodbc) not installed")
            
            # Handle named instances (SERVER\INSTANCE) vs regular connections
            is_named_instance = config.get('is_named_instance', False)
            if is_named_instance:
                # Named instances use SQL Server Browser to resolve port
                server_part = config['host']
            else:
                # Regular connection with explicit port
                server_part = f"{config['host']},{config['port']}"
            
            conn_str = (
                f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                f"SERVER={server_part};"
                f"DATABASE={config['database']};"
                f"UID={config['username']};"
                f"PWD={config['password']};"
                f"Connection Timeout=30;"
                f"TrustServerCertificate=yes;"
            )
            conn = pyodbc.connect(conn_str, autocommit=False, timeout=30)
            
        else:
            raise UnsupportedDatabaseError(f"Unsupported database type: {db_type}")
        
        yield conn
        
    except Exception as e:
        logger.exception(f"Writable database connection error for {db_type}")
        raise DatabaseConnectionError(f"Failed to connect to {db_type} for write: {str(e)}")
        
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def execute_dml(
    config: Dict[str, Any],
    statement: str,
    datastore_id: str = ""
) -> Dict[str, Any]:
    """
    Execute a DML statement (INSERT, UPDATE, DELETE) on the database.
    
    Args:
        config: Database configuration
        statement: SQL DML statement to execute
        datastore_id: Optional datastore ID for cache invalidation
    
    Returns:
        Dict with 'success', 'affected_rows', 'message'
    """
    db_type = config['db_type']
    
    # Validate it's a DML statement (not DDL or dangerous operations)
    stmt_upper = statement.strip().upper()
    allowed_prefixes = ('INSERT', 'UPDATE', 'DELETE')
    
    if not any(stmt_upper.startswith(prefix) for prefix in allowed_prefixes):
        raise ValueError(f"Only INSERT, UPDATE, DELETE statements are allowed. Got: {stmt_upper[:20]}...")
    
    # Block dangerous patterns
    dangerous_patterns = [
        'DROP ', 'TRUNCATE ', 'ALTER ', 'CREATE ', 'GRANT ', 'REVOKE ',
        '--', ';--', '/*', '*/', 'EXEC ', 'EXECUTE ', 'xp_', 'sp_'
    ]
    for pattern in dangerous_patterns:
        if pattern in stmt_upper:
            raise ValueError(f"Dangerous SQL pattern detected: {pattern}")
    
    affected_rows = 0
    
    try:
        with get_connection_writable(config) as conn:
            if db_type == 'postgresql':
                with conn.cursor() as cursor:
                    cursor.execute(statement)
                    affected_rows = cursor.rowcount
                    conn.commit()
                    
            elif db_type == 'mysql':
                with conn.cursor() as cursor:
                    cursor.execute(statement)
                    affected_rows = cursor.rowcount
                    conn.commit()
                    
            elif db_type == 'mssql':
                cursor = conn.cursor()
                cursor.execute(statement)
                affected_rows = cursor.rowcount
                conn.commit()
                cursor.close()
        
        # Invalidate cache after successful DML
        if CACHE_AVAILABLE and datastore_id:
            invalidate_cache(datastore_id)
            logger.info(f"Cache invalidated after DML operation for datastore: {datastore_id}")
        
        logger.info(f"DML executed successfully. Affected rows: {affected_rows}")
        
        return {
            'success': True,
            'affected_rows': affected_rows,
            'message': f"Successfully executed. {affected_rows} row(s) affected.",
            'statement_type': stmt_upper.split()[0],
        }
        
    except Exception as e:
        logger.exception(f"DML execution failed: {statement[:50]}...")
        return {
            'success': False,
            'affected_rows': 0,
            'message': str(e),
            'error': str(e),
        }


def get_cache_key(datastore_id: str, key_type: str, extra: str = "") -> str:
    """Generate a cache key for database metadata."""
    base = f"online_db:{datastore_id}:{key_type}"
    if extra:
        hash_val = hashlib.md5(extra.encode()).hexdigest()[:8]
        base = f"{base}:{hash_val}"
    return base


def list_tables(config: Dict[str, Any], datastore_id: str = "") -> List[Dict[str, Any]]:
    """
    List all tables in the database with row counts.
    
    Returns cached results if available.
    """
    db_type = config['db_type']
    
    # Check cache first
    if CACHE_AVAILABLE and datastore_id:
        cache_key = get_cache_key(datastore_id, "tables")
        cached = cache.get(cache_key)
        if cached:
            logger.info(f"Cache HIT for table list: {datastore_id}")
            return cached
    
    tables = []
    
    with get_connection(config) as conn:
        if db_type == 'postgresql':
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                # Get tables with row counts from statistics
                cursor.execute("""
                    SELECT 
                        schemaname,
                        relname as table_name,
                        COALESCE(n_live_tup, 0) as row_count
                    FROM pg_stat_user_tables
                    WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
                    ORDER BY relname
                """)
                for row in cursor.fetchall():
                    tables.append({
                        'table_name': row['table_name'],
                        'schema': row['schemaname'],
                        'row_count': row['row_count'] or 0,
                    })
                
                # Check if all row counts are 0 (stale statistics)
                # If so, use actual COUNT(*) for more accurate counts (slower but accurate)
                all_zero = all(t['row_count'] == 0 for t in tables)
                if all_zero and tables:
                    logger.info("PostgreSQL statistics are stale (all 0). Using COUNT(*) for accurate counts...")
                    for table_info in tables:
                        try:
                            table_name = table_info['table_name']
                            # Quote table name for PostgreSQL (required for case-sensitive names)
                            cursor.execute(f'SELECT COUNT(*) as cnt FROM "{table_name}"')
                            result = cursor.fetchone()
                            if result:
                                table_info['row_count'] = result['cnt'] or 0
                        except Exception as e:
                            logger.warning(f"Could not get count for table {table_name}: {e}")
                            table_info['row_count'] = 0
                    
        elif db_type == 'mysql':
            with conn.cursor() as cursor:
                cursor.execute(f"""
                    SELECT 
                        TABLE_NAME as table_name,
                        TABLE_ROWS as row_count,
                        TABLE_SCHEMA as `schema`
                    FROM information_schema.TABLES
                    WHERE TABLE_SCHEMA = %s
                    ORDER BY TABLE_NAME
                """, (config['database'],))
                for row in cursor.fetchall():
                    tables.append({
                        'table_name': row['table_name'],
                        'schema': row['schema'],
                        'row_count': row['row_count'] or 0,
                    })
                    
        elif db_type == 'mssql':
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    t.name AS table_name,
                    s.name AS schema_name,
                    p.rows AS row_count
                FROM sys.tables t
                INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
                INNER JOIN sys.partitions p ON t.object_id = p.object_id
                WHERE p.index_id IN (0, 1)
                ORDER BY t.name
            """)
            columns = [desc[0] for desc in cursor.description]
            for row in cursor.fetchall():
                row_dict = dict(zip(columns, row))
                tables.append({
                    'table_name': row_dict['table_name'],
                    'schema': row_dict['schema_name'],
                    'row_count': row_dict['row_count'] or 0,
                })
            cursor.close()
    
    # Cache for 1 hour
    if CACHE_AVAILABLE and datastore_id:
        cache_key = get_cache_key(datastore_id, "tables")
        cache.set(cache_key, tables, timeout=3600)
        logger.info(f"Cached table list for: {datastore_id}")
    
    return tables


def get_table_schema(config: Dict[str, Any], table_name: str, datastore_id: str = "") -> List[Dict[str, Any]]:
    """
    Get column schema for a table.
    """
    db_type = config['db_type']
    
    # Check cache
    if CACHE_AVAILABLE and datastore_id:
        cache_key = get_cache_key(datastore_id, "schema", table_name)
        cached = cache.get(cache_key)
        if cached:
            return cached
    
    columns = []
    
    with get_connection(config) as conn:
        if db_type == 'postgresql':
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT 
                        column_name,
                        data_type,
                        is_nullable,
                        column_default,
                        character_maximum_length
                    FROM information_schema.columns
                    WHERE table_name = %s
                    ORDER BY ordinal_position
                """, (table_name,))
                for row in cursor.fetchall():
                    columns.append({
                        'name': row['column_name'],
                        'type': row['data_type'].upper(),
                        'nullable': row['is_nullable'] == 'YES',
                        'default': row['column_default'],
                        'max_length': row['character_maximum_length'],
                    })
                    
        elif db_type == 'mysql':
            with conn.cursor() as cursor:
                cursor.execute(f"""
                    SELECT 
                        COLUMN_NAME as column_name,
                        DATA_TYPE as data_type,
                        IS_NULLABLE as is_nullable,
                        COLUMN_DEFAULT as column_default,
                        CHARACTER_MAXIMUM_LENGTH as max_length
                    FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                    ORDER BY ORDINAL_POSITION
                """, (config['database'], table_name))
                for row in cursor.fetchall():
                    columns.append({
                        'name': row['column_name'],
                        'type': row['data_type'].upper(),
                        'nullable': row['is_nullable'] == 'YES',
                        'default': row['column_default'],
                        'max_length': row['max_length'],
                    })
                    
        elif db_type == 'mssql':
            cursor = conn.cursor()
            cursor.execute(f"""
                SELECT 
                    COLUMN_NAME,
                    DATA_TYPE,
                    IS_NULLABLE,
                    COLUMN_DEFAULT,
                    CHARACTER_MAXIMUM_LENGTH
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_NAME = ?
                ORDER BY ORDINAL_POSITION
            """, (table_name,))
            col_names = [desc[0] for desc in cursor.description]
            for row in cursor.fetchall():
                row_dict = dict(zip(col_names, row))
                columns.append({
                    'name': row_dict['COLUMN_NAME'],
                    'type': row_dict['DATA_TYPE'].upper(),
                    'nullable': row_dict['IS_NULLABLE'] == 'YES',
                    'default': row_dict['COLUMN_DEFAULT'],
                    'max_length': row_dict['CHARACTER_MAXIMUM_LENGTH'],
                })
            cursor.close()
    
    # Cache for 1 hour
    if CACHE_AVAILABLE and datastore_id:
        cache_key = get_cache_key(datastore_id, "schema", table_name)
        cache.set(cache_key, columns, timeout=3600)
    
    return columns


def get_foreign_keys(config: Dict[str, Any], datastore_id: str = "") -> List[Dict[str, Any]]:
    """
    Get all foreign key relationships for the database.
    
    Returns a list of relationships with:
    - table_name: The table that has the foreign key
    - column_name: The column that is a foreign key
    - referenced_table: The table being referenced
    - referenced_column: The column being referenced
    """
    db_type = config['db_type']
    
    # Check cache
    if CACHE_AVAILABLE and datastore_id:
        cache_key = get_cache_key(datastore_id, "foreign_keys")
        cached = cache.get(cache_key)
        if cached:
            logger.info(f"Cache HIT for foreign keys: {datastore_id}")
            return cached
    
    foreign_keys = []
    
    with get_connection(config) as conn:
        if db_type == 'postgresql':
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT
                        tc.table_name,
                        kcu.column_name,
                        ccu.table_name AS referenced_table,
                        ccu.column_name AS referenced_column,
                        tc.constraint_name
                    FROM information_schema.table_constraints AS tc
                    JOIN information_schema.key_column_usage AS kcu
                        ON tc.constraint_name = kcu.constraint_name
                        AND tc.table_schema = kcu.table_schema
                    JOIN information_schema.constraint_column_usage AS ccu
                        ON ccu.constraint_name = tc.constraint_name
                        AND ccu.table_schema = tc.table_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY'
                    ORDER BY tc.table_name, kcu.column_name
                """)
                for row in cursor.fetchall():
                    foreign_keys.append({
                        'table_name': row['table_name'],
                        'column_name': row['column_name'],
                        'referenced_table': row['referenced_table'],
                        'referenced_column': row['referenced_column'],
                        'constraint_name': row['constraint_name'],
                    })
                    
        elif db_type == 'mysql':
            with conn.cursor() as cursor:
                cursor.execute(f"""
                    SELECT
                        TABLE_NAME as table_name,
                        COLUMN_NAME as column_name,
                        REFERENCED_TABLE_NAME as referenced_table,
                        REFERENCED_COLUMN_NAME as referenced_column,
                        CONSTRAINT_NAME as constraint_name
                    FROM information_schema.KEY_COLUMN_USAGE
                    WHERE TABLE_SCHEMA = %s
                    AND REFERENCED_TABLE_NAME IS NOT NULL
                    ORDER BY TABLE_NAME, COLUMN_NAME
                """, (config['database'],))
                for row in cursor.fetchall():
                    foreign_keys.append({
                        'table_name': row['table_name'],
                        'column_name': row['column_name'],
                        'referenced_table': row['referenced_table'],
                        'referenced_column': row['referenced_column'],
                        'constraint_name': row['constraint_name'],
                    })
                    
        elif db_type == 'mssql':
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    tp.name AS table_name,
                    cp.name AS column_name,
                    tr.name AS referenced_table,
                    cr.name AS referenced_column,
                    fk.name AS constraint_name
                FROM sys.foreign_keys AS fk
                INNER JOIN sys.foreign_key_columns AS fkc
                    ON fk.object_id = fkc.constraint_object_id
                INNER JOIN sys.tables AS tp
                    ON fkc.parent_object_id = tp.object_id
                INNER JOIN sys.columns AS cp
                    ON fkc.parent_object_id = cp.object_id
                    AND fkc.parent_column_id = cp.column_id
                INNER JOIN sys.tables AS tr
                    ON fkc.referenced_object_id = tr.object_id
                INNER JOIN sys.columns AS cr
                    ON fkc.referenced_object_id = cr.object_id
                    AND fkc.referenced_column_id = cr.column_id
                ORDER BY tp.name, cp.name
            """)
            columns = [desc[0] for desc in cursor.description]
            for row in cursor.fetchall():
                row_dict = dict(zip(columns, row))
                foreign_keys.append({
                    'table_name': row_dict['table_name'],
                    'column_name': row_dict['column_name'],
                    'referenced_table': row_dict['referenced_table'],
                    'referenced_column': row_dict['referenced_column'],
                    'constraint_name': row_dict['constraint_name'],
                })
            cursor.close()
    
    # Cache for 1 hour
    if CACHE_AVAILABLE and datastore_id:
        cache_key = get_cache_key(datastore_id, "foreign_keys")
        cache.set(cache_key, foreign_keys, timeout=3600)
        logger.info(f"Cached {len(foreign_keys)} foreign keys for: {datastore_id}")
    
    return foreign_keys


def get_table_rows(
    config: Dict[str, Any],
    table_name: str,
    limit: int = 250,
    offset: int = 0,
    order_by: Optional[str] = None,
    datastore_id: str = ""
) -> Dict[str, Any]:
    """
    Get paginated rows from a table.
    
    Returns:
        Dict with 'rows', 'columns', 'total_count', 'pagination'
    """
    db_type = config['db_type']
    
    # Check cache for row count
    total_count = None
    if CACHE_AVAILABLE and datastore_id:
        count_cache_key = get_cache_key(datastore_id, "count", table_name)
        total_count = cache.get(count_cache_key)
    
    rows = []
    columns = []
    
    # Sanitize table name to prevent SQL injection
    safe_table_name = re.sub(r'[^\w]', '', table_name)
    
    with get_connection(config) as conn:
        if db_type == 'postgresql':
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                # Get total count if not cached
                if total_count is None:
                    cursor.execute(f'SELECT COUNT(*) as cnt FROM "{safe_table_name}"')
                    total_count = cursor.fetchone()['cnt']
                    
                    if CACHE_AVAILABLE and datastore_id:
                        cache.set(count_cache_key, total_count, timeout=3600)
                
                # Get paginated rows
                order_clause = f'ORDER BY "{order_by}"' if order_by else ''
                cursor.execute(
                    f'SELECT * FROM "{safe_table_name}" {order_clause} LIMIT %s OFFSET %s',
                    (limit, offset)
                )
                rows = [_serialize_row(dict(row)) for row in cursor.fetchall()]
                if rows:
                    columns = list(rows[0].keys())
                    
        elif db_type == 'mysql':
            with conn.cursor() as cursor:
                if total_count is None:
                    cursor.execute(f'SELECT COUNT(*) as cnt FROM `{safe_table_name}`')
                    result = cursor.fetchone()
                    total_count = result['cnt']
                    
                    if CACHE_AVAILABLE and datastore_id:
                        cache.set(count_cache_key, total_count, timeout=3600)
                
                order_clause = f'ORDER BY `{order_by}`' if order_by else ''
                cursor.execute(
                    f'SELECT * FROM `{safe_table_name}` {order_clause} LIMIT %s OFFSET %s',
                    (limit, offset)
                )
                rows = [_serialize_row(dict(row)) for row in cursor.fetchall()]
                if rows:
                    columns = list(rows[0].keys())
                    
        elif db_type == 'mssql':
            cursor = conn.cursor()
            
            if total_count is None:
                cursor.execute(f'SELECT COUNT(*) FROM [{safe_table_name}]')
                total_count = cursor.fetchone()[0]
                
                if CACHE_AVAILABLE and datastore_id:
                    cache.set(count_cache_key, total_count, timeout=3600)
            
            # SQL Server pagination syntax
            order_clause = f'ORDER BY [{order_by}]' if order_by else 'ORDER BY (SELECT NULL)'
            cursor.execute(f"""
                SELECT * FROM [{safe_table_name}]
                {order_clause}
                OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
            """, (offset, limit))
            
            columns = [desc[0] for desc in cursor.description]
            rows = [_serialize_row(dict(zip(columns, row))) for row in cursor.fetchall()]
            cursor.close()
    
    return {
        'rows': rows,
        'columns': columns,
        'total_count': total_count,
        'pagination': {
            'limit': limit,
            'offset': offset,
            'has_more': (offset + len(rows)) < total_count,
            'page': offset // limit + 1 if limit else 1,
            'total_pages': (total_count + limit - 1) // limit if limit else 1,
        }
    }


def execute_query(
    config: Dict[str, Any],
    query: str,
    limit: int = 1000,
    datastore_id: str = ""
) -> Dict[str, Any]:
    """
    Execute a read-only SQL query.
    
    Returns:
        Dict with 'rows', 'columns', 'row_count'
    """
    db_type = config['db_type']

    
    # Check cache for query results
    if CACHE_AVAILABLE and datastore_id:
        query_hash = hashlib.md5(query.encode()).hexdigest()[:16]
        cache_key = get_cache_key(datastore_id, "query", query_hash)
        cached = cache.get(cache_key)
        if cached:
            logger.info(f"Cache HIT for query: {query[:50]}...")
            return cached
    
    rows = []
    columns = []
    
    # Add LIMIT if not present (safety measure)
    # Be very careful - only add LIMIT to truly simple SELECT queries
    query_upper = query.strip().upper()
    query_trimmed = query.strip().rstrip(';')
    
    # Check if LIMIT is already present
    has_limit = any(kw in query_upper for kw in ['LIMIT ', 'TOP ', 'FETCH NEXT', 'FETCH FIRST', 'ROWNUM'])
    
    # Don't add LIMIT to complex queries
    is_complex = any([
        ';' in query_trimmed,                    # Multiple statements
        'UNION' in query_upper,                  # UNION queries
        'GROUP BY' in query_upper,               # Aggregation
        'HAVING' in query_upper,                 # Having clause
        query_upper.count('SELECT') > 1,         # Subqueries
        query_upper.count('(') > 2,              # Complex nesting
        not query_upper.strip().startswith('SELECT'),  # Not a SELECT
    ])
    
    needs_limit = not has_limit and not is_complex
    
    if needs_limit:
        if db_type == 'mssql':
            # SQL Server uses TOP
            query = query_trimmed.replace('SELECT', f'SELECT TOP {limit}', 1)
        else:
            # MySQL/PostgreSQL use LIMIT
            query = f"{query_trimmed} LIMIT {limit}"
    else:
        # Use trimmed query (remove trailing semicolon)
        query = query_trimmed


    
    with get_connection(config) as conn:
        if db_type == 'postgresql':
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(query)
                raw_rows = cursor.fetchall()
                rows = [_serialize_row(dict(row)) for row in raw_rows]
                if rows:
                    columns = list(rows[0].keys())
                    
        elif db_type == 'mysql':
            with conn.cursor() as cursor:
                cursor.execute(query)
                raw_rows = cursor.fetchall()
                rows = [_serialize_row(dict(row)) for row in raw_rows]
                if rows:
                    columns = list(rows[0].keys())
                    
        elif db_type == 'mssql':
            cursor = conn.cursor()
            cursor.execute(query)
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            raw_rows = cursor.fetchall()
            rows = [_serialize_row(dict(zip(columns, row))) for row in raw_rows]
            cursor.close()
    
    result = {
        'rows': rows,
        'columns': columns,
        'row_count': len(rows),
    }
    
    # Cache query results for 10 minutes
    if CACHE_AVAILABLE and datastore_id:
        cache.set(cache_key, result, timeout=600)
        logger.info(f"Cached query result: {query[:50]}...")
    
    return result



def invalidate_cache(datastore_id: str):
    """Invalidate all cached data for a datastore."""
    if CACHE_AVAILABLE:
        try:
            cache.delete_pattern(f"online_db:{datastore_id}:*")
            logger.info(f"Invalidated cache for datastore: {datastore_id}")
        except Exception as e:
            logger.warning(f"Failed to invalidate cache: {e}")


def get_database_info(config: Dict[str, Any]) -> Dict[str, Any]:
    """Get database server information."""
    db_type = config['db_type']
    info = {'db_type': db_type}
    
    with get_connection(config) as conn:
        if db_type == 'postgresql':
            with conn.cursor() as cursor:
                cursor.execute("SELECT version()")
                info['version'] = cursor.fetchone()[0]
                cursor.execute("SELECT pg_database_size(current_database())")
                info['size_bytes'] = cursor.fetchone()[0]
                
        elif db_type == 'mysql':
            with conn.cursor() as cursor:
                cursor.execute("SELECT VERSION()")
                result = cursor.fetchone()
                info['version'] = result['VERSION()'] if isinstance(result, dict) else result[0]
                
        elif db_type == 'mssql':
            cursor = conn.cursor()
            cursor.execute("SELECT @@VERSION")
            info['version'] = cursor.fetchone()[0]
            cursor.close()
    
    return info
