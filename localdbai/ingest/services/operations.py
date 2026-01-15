from __future__ import annotations

import base64
import json
import logging
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Sequence
import pandas as pd


from django.conf import settings
from django.db import transaction

from ..models import DataStore, OperationLog, TableProfile

from . import storage
from .embedding_manager import EmbeddingEntry, embedding_manager
from .file_converter import csv_to_sqlite, json_to_sqlite, xml_to_sqlite, sql_to_sqlite
from .llm_client import GeminiClient
from .agents.llm_providers import (
    LLMManager, 
    LLMProvider, 
    Message, 
    MessageRole, 
    LLMConfig,
    get_llm_manager,
)
from .sandbox import execute_statements
from .sqlite_inspector import (
    describe_database,
    sample_rows,
    sample_rows,
    sqlite_connection,
)
from .data_profiler import generate_profile, assess_quality



logger = logging.getLogger(__name__)


def ingest_sqlite(uploaded_file, async_index: bool = False) -> DataStore:
    """
    Ingest an uploaded file (SQLite, CSV, JSON, XML, SQL) into a DataStore.
    
    Args:
        uploaded_file: The uploaded file object
        async_index: If True, skip indexing (caller will trigger Celery task).
                     If False, index synchronously (original behavior).
    
    Returns:
        The created DataStore object
    """
    storage.ensure_storage_dirs()
    name = Path(uploaded_file.name).stem
    file_ext = Path(uploaded_file.name).suffix.lower().lstrip('.')
    
    # Determine file type
    file_type_map = {
        'db': 'sqlite',
        'sqlite': 'sqlite',
        'sqlite3': 'sqlite',
        'csv': 'csv',
        'json': 'json',
        'xml': 'xml',
        'sql': 'sql',
    }
    file_type = file_type_map.get(file_ext, 'sqlite')
    
    datastore = DataStore(
        name=name,
        original_filename=uploaded_file.name,
        file_type=file_type,
        embedding_collection=f"datastore-{uploaded_file.name}-{uploaded_file.size}",
    )
    
    # Create temporary paths
    temp_upload_path = Path(settings.MEDIA_ROOT) / "databases" / f"temp_{datastore.id}.{file_ext}"
    temp_db_path = Path(settings.MEDIA_ROOT) / "databases" / f"{datastore.id}.sqlite"
    
    # Write uploaded file to temp location
    size = storage.write_uploaded_file(temp_upload_path, uploaded_file)
    
    # Convert to SQLite if necessary
    table_name = Path(uploaded_file.name).stem.replace('-', '_').replace(' ', '_').replace('.', '_')
    
    if file_type == 'csv':
        csv_to_sqlite(temp_upload_path, temp_db_path, table_name=table_name)
        temp_upload_path.unlink()  # Delete temp CSV
    elif file_type == 'json':
        json_to_sqlite(temp_upload_path, temp_db_path, table_name=table_name)
        temp_upload_path.unlink()  # Delete temp JSON
    elif file_type == 'xml':
        xml_to_sqlite(temp_upload_path, temp_db_path, table_name=table_name)
        temp_upload_path.unlink()  # Delete temp XML
    elif file_type == 'sql':
        sql_to_sqlite(temp_upload_path, temp_db_path)
        temp_upload_path.unlink()  # Delete temp SQL
    else:
        # For SQLite files, just rename
        temp_upload_path.rename(temp_db_path)
    
    checksum = storage.compute_checksum(temp_db_path)

    with transaction.atomic():
        datastore.file_size = size
        datastore.db_file.name = f"databases/{temp_db_path.name}"
        datastore.checksum = checksum
        # Create collection name with filename for easy identification in Qdrant dashboard
        # Format: {filename_with_extension}_{short_uuid}
        # Example: analytics.db_a1b2c3d4 or sales.csv_e5f6g7h8
        short_id = str(datastore.id).split('-')[0]  # First 8 chars of UUID
        safe_filename = uploaded_file.name.replace(' ', '_').replace('(', '').replace(')', '')
        datastore.embedding_collection = f"{safe_filename}_{short_id}"

        
        if async_index:
            # Mark as pending indexing - Celery will handle it
            datastore.metadata = datastore.metadata or {}
            datastore.metadata['indexing_status'] = 'pending'
            datastore.save()
        else:
            # Original synchronous behavior
            datastore.save()
            _index_datastore(datastore, temp_db_path)
    
    return datastore


def reindex_datastore(datastore: DataStore) -> None:
    db_path = datastore.db_file.path
    _index_datastore(datastore, Path(db_path))


def _index_datastore(datastore: DataStore, db_path: Path) -> None:
    """Original synchronous indexing (no progress callback)."""
    _index_datastore_with_progress(datastore, db_path, progress_callback=None)


def _index_datastore_with_progress(
    datastore: DataStore, 
    db_path: Path, 
    progress_callback=None
) -> Dict[str, Any]:
    """
    Index a local SQLite datastore with optional progress tracking.
    
    Args:
        datastore: The DataStore to index
        db_path: Path to the SQLite database file
        progress_callback: Optional function(current, total, step, message, details) for progress updates
        
    Returns:
        Dict with indexing statistics
    """
    table_entries: List[EmbeddingEntry] = []
    metadata: Dict[str, Any] = {}
    
    def report_progress(current: int, total: int, step: str, message: str = "", details: dict = None):
        """Helper to report progress if callback is available."""
        if progress_callback:
            progress_callback(current, total, step, message, details)
        logger.info(f"[INDEX] {step}: {message} ({current}/{total})")

    with sqlite_connection(db_path) as conn:
        # Step 1: Scan database schema
        report_progress(5, 100, "Scanning Schema", "Reading database structure...")
        
        db_snapshot = describe_database(conn)
        metadata.update(_make_json_safe(db_snapshot))
        
        total_tables = len(db_snapshot.get("tables", []))
        report_progress(10, 100, "Scanning Schema", f"Found {total_tables} tables")

        collection_name = datastore.embedding_collection
        embedding_manager.delete_collection(collection_name)
        
        # Track which tables actually exist in the database
        actual_table_names = set()

        # Step 2: Profile each table (main progress - 10% to 80%)
        for i, table in enumerate(db_snapshot["tables"]):
            table_name = table["table_name"]
            actual_table_names.add(table_name)
            
            # Calculate progress (10-80%)
            table_progress = 10 + int((i / total_tables) * 70)
            report_progress(
                table_progress, 100, 
                "Profiling Tables", 
                f"Processing: {table_name} ({i+1}/{total_tables})",
                {"current_table": table_name, "table_index": i + 1, "total_tables": total_tables}
            )
            
            sample = _make_json_safe(sample_rows(conn, table_name, limit=3))
            
            # Generate Data Profile & Quality Report
            try:
                df = pd.read_sql_query(f"SELECT * FROM '{table_name}'", conn)
                stats = generate_profile(df)
                quality = assess_quality(stats)
                quality_score = quality["score"]
                quality_report = {
                    "stats": stats,
                    "quality": quality
                }
                quality_summary = quality["summary"]
            except Exception as e:
                logger.error(f"Profiling failed for {table_name}: {e}")
                quality_score = 0
                quality_report = {"error": str(e)}
                quality_summary = "Data profiling failed."

            profile, _created = TableProfile.objects.update_or_create(
                datastore=datastore,
                table_name=table_name,
                defaults={
                    "schema_sql": table.get("schema_sql", ""),
                    "column_details": _make_json_safe(table.get("columns", [])),
                    "row_count": table.get("row_count", 0),
                    "sample_rows": sample,
                    "quality_score": quality_score,
                    "quality_report": _make_json_safe(quality_report),
                },
            )

            summary_text = _format_table_summary(table_name, table, sample, quality_summary)

            table_entries.append(
                EmbeddingEntry(
                    id=f"{datastore.id}:{table_name}",
                    text=summary_text,
                    metadata={
                        "datastore_id": str(datastore.id),
                        "table_name": table_name,
                        "row_count": table.get("row_count", 0),
                    },
                )
            )
            profile.embedding_reference = table_entries[-1].id
            profile.save(update_fields=["embedding_reference"])

    # Step 3: Generate embeddings and store in Qdrant (80-95%)
    report_progress(85, 100, "Generating Embeddings", f"Creating vectors for {len(table_entries)} tables...")
    
    datastore.metadata = metadata
    datastore.save(update_fields=["metadata"])
    
    report_progress(90, 100, "Storing in Qdrant", "Upserting vectors to vector database...")
    embedding_manager.upsert_entries(datastore.embedding_collection, table_entries)
    
    # Step 4: Cleanup stale records (95-100%)
    report_progress(95, 100, "Cleaning Up", "Removing stale table profiles...")
    
    stale_profiles = TableProfile.objects.filter(datastore=datastore).exclude(
        table_name__in=actual_table_names
    )
    stale_count = stale_profiles.count()
    if stale_count > 0:
        logger.info(f"Removing {stale_count} stale TableProfile records from datastore {datastore.id}")
        stale_profiles.delete()
    
    report_progress(100, 100, "Complete", f"✅ Indexed {total_tables} tables successfully!")
    
    return {
        "success": True,
        "tables_count": total_tables,
        "embeddings_count": len(table_entries),
    }


def _format_table_summary(table_name: str, table: dict, sample: List[dict], quality_summary: str = "") -> str:

    columns = ", ".join(
        f"{col['name']} ({col['type']})" for col in table.get("columns", [])
    )
    summary = (
        f"Table {table_name} with columns: {columns}. "
        f"Approximate rows: {table.get('row_count', 0)}."
    )
    if sample:
        summary += f" Sample rows: {sample}."
    if quality_summary:
        summary += f" Data Quality: {quality_summary}"
    return summary


def index_online_datastore(datastore: DataStore) -> Dict[str, Any]:
    """
    Index schema and sample data from an online database into Qdrant.
    
    This enables semantic search for online databases by storing:
    - Table names and descriptions
    - Column names, types, and constraints
    - Foreign key relationships
    - Sample data (limited rows for context)
    
    Limited to prevent downloading entire databases:
    - Max 50 tables indexed
    - Max 5 sample rows per table
    - Max 20 columns per table in embedding
    """
    from .db_connection import (
        parse_connection_string,
        get_connection,
        list_tables,
        get_table_schema,
        get_foreign_keys,
        execute_query,
    )
    
    if not datastore.is_online_database:
        raise ValueError("This function is only for online databases")
    
    # CRITICAL: Close old Django connections for background thread safety
    from django.db import close_old_connections
    close_old_connections()
    
    logger.info(f"Indexing online database: {datastore.name} ({datastore.db_type})")
    
    table_entries: List[EmbeddingEntry] = []
    indexed_tables = []
    
    try:
        config = parse_connection_string(datastore.connection_string)
        
        # Get all tables (will use cache if available)
        tables_data = list_tables(config, str(datastore.id))
        
        # Get foreign key relationships for context
        try:
            foreign_keys = get_foreign_keys(config, str(datastore.id))
            fk_by_table = {}
            for fk in foreign_keys:
                table = fk['table_name']
                if table not in fk_by_table:
                    fk_by_table[table] = []
                fk_by_table[table].append(f"{fk['column_name']} → {fk['referenced_table']}.{fk['referenced_column']}")
        except Exception as e:
            logger.warning(f"Failed to get foreign keys: {e}")
            fk_by_table = {}
        
        # =====================================================================
        # SMART TABLE PRIORITIZATION FOR LARGE DATABASES
        # =====================================================================
        # 1. Sort tables by row count (most important tables first)
        # 2. Prioritize tables with foreign keys (relationship hubs)
        # 3. Limit to 200 tables max (covers most enterprise databases)
        
        MAX_TABLES = 200  # Increased from 50 to handle large databases
        
        # Sort by row count (descending) - index most important tables first
        sorted_tables = sorted(
            tables_data, 
            key=lambda t: (t.get('table_name', '') in fk_by_table, t.get('row_count', 0)), 
            reverse=True
        )
        tables_to_index = sorted_tables[:MAX_TABLES]
        
        logger.info(f"Indexing {len(tables_to_index)} of {len(tables_data)} tables (limit: {MAX_TABLES})")
        
        # Delete and recreate collection (with retry and verification)
        collection_name = datastore.embedding_collection
        if collection_name:
            # Delete existing collection
            try:
                embedding_manager.delete_collection(collection_name)
                # Wait a moment for Qdrant to process the deletion
                import time
                time.sleep(0.5)
                logger.info(f"Deleted existing collection: {collection_name}")
            except Exception as del_err:
                logger.warning(f"Could not delete collection {collection_name}: {del_err}")
        
        # =====================================================================
        # FAST INDEXING WITH COLUMNS
        # We fetch column schema for each table but skip sample data
        # This gives AI column context while staying fast (~30s for 97 tables)
        # =====================================================================
        import time
        start_time = time.time()
        
        for i, table_data in enumerate(tables_to_index):
            table_name = table_data.get('table_name')
            row_count = table_data.get('row_count', 0)
            
            # Fetch column schema (cached - fast after first call)
            try:
                columns = get_table_schema(config, table_name, str(datastore.id))
                # Format columns as "col_name (type)" list
                col_descriptions = ", ".join(
                    f"{c.get('name', 'unknown')} ({c.get('type', 'unknown')})"
                    for c in columns[:30]  # Limit to 30 columns per table
                )
            except Exception as e:
                logger.warning(f"Failed to get schema for {table_name}: {e}")
                col_descriptions = ""
            
            # Include foreign key relationships if available
            fk_info = ""
            if table_name in fk_by_table:
                fk_info = f" Relationships: {', '.join(fk_by_table[table_name])}."
            
            # Create rich summary text for embedding (with column info)
            summary_text = f"Table {table_name} in {datastore.db_type} database."
            if col_descriptions:
                summary_text += f" Columns: {col_descriptions}."
            summary_text += f" Approximate rows: {row_count}.{fk_info}"
            
            # Create embedding entry
            table_entries.append(
                EmbeddingEntry(
                    id=f"{datastore.id}:{table_name}",
                    text=summary_text,
                    metadata={
                        "datastore_id": str(datastore.id),
                        "table_name": table_name,
                        "row_count": row_count,
                        "db_type": datastore.db_type,
                        "is_online": True,
                    },
                )
            )
            
            indexed_tables.append(table_name)
            
            # Progress logging every 20 tables
            if (i + 1) % 20 == 0:
                logger.info(f"Indexed {i + 1}/{len(tables_to_index)} tables...")
        
        elapsed = time.time() - start_time
        logger.info(f"Prepared {len(table_entries)} table entries in {elapsed:.1f}s")
        
        # Upsert all embeddings to Qdrant - THIS IS THE MAIN GOAL
        if table_entries and collection_name:
            embedding_manager.upsert_entries(collection_name, table_entries)
            logger.info(f"✅ Indexed {len(table_entries)} tables in Qdrant for {datastore.name}")
        
        # Update datastore metadata (refresh from DB first to avoid stale object)
        try:
            from django.db import close_old_connections
            close_old_connections()
            
            fresh_datastore = DataStore.objects.get(id=datastore.id)
            if fresh_datastore.metadata is None:
                fresh_datastore.metadata = {}
            fresh_datastore.metadata.update({
                'schema_indexed': True,
                'indexed_tables': len(indexed_tables),
                'total_tables': len(tables_data),
                'indexed_at': datetime.now().isoformat(),
            })
            fresh_datastore.save(update_fields=['metadata'])
        except DataStore.DoesNotExist:
            logger.warning(f"Datastore {datastore.id} was deleted during indexing")
        except Exception as save_err:
            logger.warning(f"Failed to update datastore metadata: {save_err}")
        
        return {
            'success': True,
            'indexed_tables': len(indexed_tables),
            'total_tables': len(tables_data),
            'skipped': len(tables_data) - len(indexed_tables),
            'message': f"Indexed {len(indexed_tables)} tables in Qdrant for semantic search",
        }
        
    except Exception as e:
        logger.exception(f"Failed to index online database: {datastore.name}")
        return {
            'success': False,
            'error': str(e),
            'indexed_tables': len(indexed_tables),
        }


def index_online_datastore_with_progress(
    datastore: DataStore, 
    progress_callback=None
) -> Dict[str, Any]:
    """
    Index schema from an online database into Qdrant with progress tracking.
    
    Args:
        datastore: The online DataStore to index
        progress_callback: Optional function(current, total, step, message, details) for progress updates
        
    Returns:
        Dict with indexing statistics
    """
    from .db_connection import (
        parse_connection_string,
        get_connection,
        list_tables,
        get_table_schema,
        get_foreign_keys,
        execute_query,
    )
    
    if not datastore.is_online_database:
        raise ValueError("This function is only for online databases")
    
    # CRITICAL: Close old Django connections for background thread safety
    from django.db import close_old_connections
    close_old_connections()
    
    def report_progress(current: int, total: int, step: str, message: str = "", details: dict = None):
        """Helper to report progress if callback is available."""
        if progress_callback:
            progress_callback(current, total, step, message, details)
        logger.info(f"[ONLINE INDEX] {step}: {message} ({current}/{total})")
    
    logger.info(f"Indexing online database with progress: {datastore.name} ({datastore.db_type})")
    
    table_entries: List[EmbeddingEntry] = []
    indexed_tables = []
    
    try:
        # Step 1: Connect to database (0-5%)
        report_progress(1, 100, "Connecting", f"Connecting to {datastore.db_type} database...")
        
        config = parse_connection_string(datastore.connection_string)
        
        # Step 2: Fetch table list (5-10%)
        report_progress(5, 100, "Listing Tables", "Fetching table list...")
        
        tables_data = list_tables(config, str(datastore.id))
        total_tables = len(tables_data)
        
        report_progress(10, 100, "Listing Tables", f"Found {total_tables} tables")
        
        # Get foreign key relationships for context
        try:
            foreign_keys = get_foreign_keys(config, str(datastore.id))
            fk_by_table = {}
            for fk in foreign_keys:
                table = fk['table_name']
                if table not in fk_by_table:
                    fk_by_table[table] = []
                fk_by_table[table].append(f"{fk['column_name']} → {fk['referenced_table']}.{fk['referenced_column']}")
        except Exception as e:
            logger.warning(f"Failed to get foreign keys: {e}")
            fk_by_table = {}
        
        # Smart table prioritization
        MAX_TABLES = 200
        
        sorted_tables = sorted(
            tables_data, 
            key=lambda t: (t.get('table_name', '') in fk_by_table, t.get('row_count', 0)), 
            reverse=True
        )
        tables_to_index = sorted_tables[:MAX_TABLES]
        
        # Delete and recreate collection
        collection_name = datastore.embedding_collection
        if collection_name:
            try:
                embedding_manager.delete_collection(collection_name)
                import time
                time.sleep(0.5)
            except Exception as del_err:
                logger.warning(f"Could not delete collection {collection_name}: {del_err}")
        
        # Step 3: Process each table (10-85%)
        import time
        start_time = time.time()
        
        for i, table_data in enumerate(tables_to_index):
            table_name = table_data.get('table_name')
            row_count = table_data.get('row_count', 0)
            
            # Calculate progress (10-85%)
            table_progress = 10 + int((i / len(tables_to_index)) * 75)
            report_progress(
                table_progress, 100, 
                "Processing Tables", 
                f"Scanning: {table_name} ({i+1}/{len(tables_to_index)})",
                {
                    "current_table": table_name, 
                    "table_index": i + 1, 
                    "total_tables": len(tables_to_index),
                    "row_count": row_count,
                }
            )
            
            # Fetch column schema
            try:
                columns = get_table_schema(config, table_name, str(datastore.id))
                col_descriptions = ", ".join(
                    f"{c.get('name', 'unknown')} ({c.get('type', 'unknown')})"
                    for c in columns[:30]
                )
            except Exception as e:
                logger.warning(f"Failed to get schema for {table_name}: {e}")
                col_descriptions = ""
            
            # Include foreign key relationships if available
            fk_info = ""
            if table_name in fk_by_table:
                fk_info = f" Relationships: {', '.join(fk_by_table[table_name])}."
            
            # Create rich summary text for embedding
            summary_text = f"Table {table_name} in {datastore.db_type} database."
            if col_descriptions:
                summary_text += f" Columns: {col_descriptions}."
            summary_text += f" Approximate rows: {row_count}.{fk_info}"
            
            # Create embedding entry
            table_entries.append(
                EmbeddingEntry(
                    id=f"{datastore.id}:{table_name}",
                    text=summary_text,
                    metadata={
                        "datastore_id": str(datastore.id),
                        "table_name": table_name,
                        "row_count": row_count,
                        "db_type": datastore.db_type,
                        "is_online": True,
                    },
                )
            )
            
            indexed_tables.append(table_name)
        
        elapsed = time.time() - start_time
        logger.info(f"Prepared {len(table_entries)} table entries in {elapsed:.1f}s")
        
        # Step 4: Generate and store embeddings (85-95%)
        report_progress(88, 100, "Generating Embeddings", f"Creating vectors for {len(table_entries)} tables...")
        
        if table_entries and collection_name:
            report_progress(92, 100, "Storing in Qdrant", "Upserting vectors to Qdrant...")
            embedding_manager.upsert_entries(collection_name, table_entries)
            logger.info(f"✅ Indexed {len(table_entries)} tables in Qdrant for {datastore.name}")
        
        # Step 5: Update metadata (95-100%)
        report_progress(95, 100, "Finalizing", "Updating datastore metadata...")
        
        try:
            close_old_connections()
            
            fresh_datastore = DataStore.objects.get(id=datastore.id)
            if fresh_datastore.metadata is None:
                fresh_datastore.metadata = {}
            fresh_datastore.metadata.update({
                'schema_indexed': True,
                'indexed_tables': len(indexed_tables),
                'total_tables': len(tables_data),
                'indexed_at': datetime.now().isoformat(),
            })
            fresh_datastore.save(update_fields=['metadata'])
        except DataStore.DoesNotExist:
            logger.warning(f"Datastore {datastore.id} was deleted during indexing")
        except Exception as save_err:
            logger.warning(f"Failed to update datastore metadata: {save_err}")
        
        report_progress(100, 100, "Complete", f"✅ Indexed {len(indexed_tables)} tables successfully!")
        
        return {
            'success': True,
            'indexed_tables': len(indexed_tables),
            'total_tables': len(tables_data),
            'skipped': len(tables_data) - len(indexed_tables),
            'message': f"Indexed {len(indexed_tables)} tables in Qdrant for semantic search",
        }
        
    except Exception as e:
        logger.exception(f"Failed to index online database: {datastore.name}")
        return {
            'success': False,
            'error': str(e),
            'indexed_tables': len(indexed_tables),
        }


def _make_json_safe(value: Any) -> Any:
    if isinstance(value, bytes):
        return "base64:" + base64.b64encode(value).decode("utf-8")
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {key: _make_json_safe(val) for key, val in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_make_json_safe(item) for item in value]
    return value


def ask_datastore(
    datastore: DataStore,
    question: str,
    related_ids: Sequence[str] | None = None,
    llm_provider: str = "gemini",
) -> Dict[str, object]:
    if related_ids is None:
        related_ids = []

    # Check if this is an online database
    if datastore.is_online_database:
        return _ask_online_datastore(datastore, question, llm_provider)
    
    # Local SQLite file handling
    context = _build_context(datastore, question, related_ids)
    operation = OperationLog.objects.create(
        datastore=datastore,
        action="query",
        prompt=question,
        llm_plan={},
    )

    try:
        plan = _plan_operation(context)
        operation.llm_plan = plan
        
        # Validate that referenced tables exist before execution
        # _validate_plan_tables(datastore, plan, related_ids)  # Disabled for cross-database ops
        
        results = _execute_plan(datastore, plan, related_ids)
        
        # CRITICAL: Reindex the datastore after executing SQL to keep Django models in sync
        # This ensures the UI reflects any schema or data changes (INSERT, UPDATE, DELETE, DROP TABLE, CREATE TABLE, etc.)
        sql_statements = plan.get("sql")
        if sql_statements:
            logger.info(f"Reindexing datastore {datastore.id} after SQL execution to sync Django models")
            _index_datastore(datastore, Path(datastore.db_file.path))
        
        operation.response_payload = results
        operation.status = OperationLog.STATUS_SUCCESS
        operation.save(update_fields=["llm_plan", "response_payload", "status"])
        return {
            "plan": plan,
            "results": results,
        }
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("Failed to run query")
        operation.status = OperationLog.STATUS_FAILED
        operation.error_message = str(exc)
        operation.save(update_fields=["status", "error_message"])
        raise


def _ask_online_datastore(datastore: DataStore, question: str, llm_provider: str = "gemini") -> Dict[str, object]:
    """Handle queries for online databases using native database connections.
    
    Supports both read (SELECT) and write (INSERT, UPDATE, DELETE) operations.
    Uses SQLite mirror for fast SELECT queries when available.
    Caches query results in Redis for faster repeat queries.
    """
    import hashlib
    from django.core.cache import cache
    
    from .db_connection import (
        parse_connection_string,
        execute_query,
        execute_dml,
        list_tables,
        get_table_schema,
        invalidate_cache,
    )
    
    # Import fast caching utilities
    try:
        from .online_db_cache import (
            export_datastore_to_json,
            execute_fast_query,
            invalidate_datastore_cache,
            get_cache_status,
            get_sqlite_mirror_path,
            schedule_mirror_refresh,
        )
        FAST_CACHE_AVAILABLE = True
    except ImportError:
        FAST_CACHE_AVAILABLE = False
        logger.warning("Fast cache module not available, using direct queries")
    
    # ==========================================================================
    # CHECK REDIS CACHE FOR QUERY RESULTS
    # ==========================================================================
    def _get_query_cache_key(datastore_id: str, q: str) -> str:
        """Generate unique cache key from question."""
        normalized = q.lower().strip()
        hash_val = hashlib.md5(normalized.encode()).hexdigest()[:16]
        return f"online_query:{datastore_id}:{hash_val}"
    
    cache_key = _get_query_cache_key(str(datastore.id), question)
    cached_result = cache.get(cache_key)
    
    if cached_result:
        logger.info(f"✓ Cache HIT for online query: {question[:50]}...")
        # Still create operation log for tracking
        OperationLog.objects.create(
            datastore=datastore,
            action="query",
            prompt=question,
            llm_plan=cached_result.get("plan", {}),
            response_payload=cached_result.get("results", {}),
            status=OperationLog.STATUS_SUCCESS,
        )
        return {**cached_result, "from_cache": True}
    
    logger.info(f"✗ Cache MISS for online query: {question[:50]}...")
    
    # ==========================================================================
    # QUICK QUERY MODE - TEMPORARILY DISABLED
    # Skip AI for common simple queries (INSTANT!)
    # ==========================================================================
    # NOTE: Commented out for testing - all queries now go through AI
    # question_lower = question.lower().strip()
    # 
    # # Patterns that can be answered instantly without AI
    # quick_query_patterns = {
    #     # Table listing patterns
    #     ("list", "table"): "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name",
    #     ("show", "table"): "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name",
    #     ("all", "table"): "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name",
    #     ("get", "table"): "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name",
    #     ("give", "table"): "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name",
    #     
    #     # Table count patterns
    #     ("how many", "table"): "SELECT COUNT(*) as table_count FROM information_schema.tables WHERE table_schema = DATABASE()",
    #     ("count", "table"): "SELECT COUNT(*) as table_count FROM information_schema.tables WHERE table_schema = DATABASE()",
    #     ("number of", "table"): "SELECT COUNT(*) as table_count FROM information_schema.tables WHERE table_schema = DATABASE()",
    #     
    #     # Table with row counts
    #     ("table", "row"): "SELECT table_name, table_rows as row_count FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_rows DESC",
    #     ("size", "table"): "SELECT table_name, table_rows as row_count FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_rows DESC",
    # }
    # 
    # # Check if question matches any quick query pattern
    # quick_sql = None
    # for (pattern1, pattern2), sql in quick_query_patterns.items():
    #     if pattern1 in question_lower and pattern2 in question_lower:
    #         # Adapt SQL for database type
    #         if datastore.db_type == 'postgres':
    #             sql = sql.replace("table_schema = DATABASE()", "table_schema = 'public'")
    #             sql = sql.replace("table_rows", "(SELECT COUNT(*) FROM information_schema.tables)")
    #         elif datastore.db_type == 'mssql':
    #             sql = sql.replace("information_schema.tables WHERE table_schema = DATABASE()", "sys.tables")
    #             sql = sql.replace("table_name", "name")
    #             sql = sql.replace("table_rows", "(SELECT SUM(rows) FROM sys.partitions WHERE object_id = t.object_id)")
    #         quick_sql = sql
    #         logger.info(f"⚡ Quick Query Mode activated for: {question[:50]}...")
    #         break
    # 
    # if quick_sql:
    #     # Execute directly without AI - INSTANT!
    #     try:
    #         config = parse_connection_string(datastore.connection_string)
    #         result = execute_query(config, quick_sql, 1000, str(datastore.id))
    #         
    #         quick_result = {
    #             "plan": {
    #                 "action": "Quick query (AI bypassed for speed)",
    #                 "sql": [quick_sql],
    #                 "commentary": f"⚡ Instant query - AI was bypassed because this is a common question.",
    #             },
    #             "results": {
    #                 "primary_sql": result.get("rows", []),
    #                 "columns": result.get("columns", []),
    #                 "row_count": result.get("row_count", 0),
    #                 "commentary": f"Query completed instantly using Quick Query Mode.",
    #                 "query_source": "quick_mode",
    #             },
    #             "quick_mode": True,
    #         }
    #         
    #         # Cache for 10 minutes
    #         cache.set(cache_key, quick_result, timeout=600)
    #         
    #         # Log operation
    #         OperationLog.objects.create(
    #             datastore=datastore,
    #             action="query",
    #             prompt=question,
    #             llm_plan=quick_result["plan"],
    #             response_payload=quick_result["results"],
    #             status=OperationLog.STATUS_SUCCESS,
    #         )
    #         
    #         return quick_result
    #         
    #     except Exception as e:
    #         logger.warning(f"Quick query failed, falling back to AI: {e}")
    
    # ==========================================================================
    # STANDARD AI QUERY MODE (with FAST SCHEMA CACHING)
    # ==========================================================================
    # PERFORMANCE OPTIMIZATION: 3-tier schema caching
    # 1. Redis cache (fastest - ~1ms)
    # 2. Datastore metadata in DB (fast - ~10ms)
    # 3. Live database query (slow - ~500-2000ms, only on first request)
    # ==========================================================================
    
    operation = OperationLog.objects.create(
        datastore=datastore,
        action="query",
        prompt=question,
        llm_plan={},
    )
    
    try:
        config = parse_connection_string(datastore.connection_string)
        
        # =======================================================================
        # FAST SCHEMA RETRIEVAL (3-tier caching)
        # =======================================================================
        schema_cache_key = f"schema_cache:{datastore.id}"
        cached_schema = cache.get(schema_cache_key)
        
        tables_data = []
        relationships = []
        schema_source = "unknown"
        
        if cached_schema:
            # TIER 1: Redis cache hit (FASTEST - ~1ms)
            tables_data = cached_schema.get("tables", [])
            relationships = cached_schema.get("relationships", [])
            schema_source = "redis_cache"
            logger.info(f"⚡ Schema loaded from Redis cache ({len(tables_data)} tables)")
        
        elif datastore.metadata and datastore.metadata.get("tables"):
            # TIER 2: Use stored metadata from database (FAST - ~10ms)
            stored_tables = datastore.metadata.get("tables", [])
            
            # Convert to minimal format for AI
            for t in stored_tables:
                if isinstance(t, dict):
                    minimal_table = {
                        "table_name": t.get("table_name") or t.get("name"),
                        "row_count": t.get("row_count", 0),
                        "columns": [],
                    }
                    # Extract column names
                    cols = t.get("columns", [])
                    for c in cols[:20]:  # Max 20 columns
                        if isinstance(c, dict):
                            minimal_table["columns"].append(c.get("name", c.get("column_name", str(c))))
                        else:
                            minimal_table["columns"].append(str(c))
                    tables_data.append(minimal_table)
            
            # Try to get relationships from stored metadata
            relationships = datastore.metadata.get("relationships", [])
            schema_source = "datastore_metadata"
            logger.info(f"📦 Schema loaded from datastore metadata ({len(tables_data)} tables)")
            
            # Cache in Redis for next time (1 hour TTL)
            cache.set(schema_cache_key, {
                "tables": tables_data,
                "relationships": relationships,
            }, timeout=3600)
        
        else:
            # TIER 3: Fetch from live database (SLOW - only on first request)
            logger.info(f"🔄 Schema not cached, fetching from live database...")
            
            if FAST_CACHE_AVAILABLE:
                try:
                    json_export = export_datastore_to_json(datastore, force_refresh=False)
                    full_tables_data = json_export.get("tables", [])
                    
                    for t in full_tables_data:
                        minimal_table = {
                            "table_name": t.get("table_name"),
                            "row_count": t.get("row_count", 0),
                            "columns": [c.get("name", c) if isinstance(c, dict) else c 
                                       for c in t.get("columns", [])[:20]],
                        }
                        tables_data.append(minimal_table)
                except Exception as e:
                    logger.warning(f"JSON export failed: {e}")
                    tables_data = list_tables(config, str(datastore.id))
            else:
                tables_data = list_tables(config, str(datastore.id))
            
            # Fetch foreign keys from live database
            try:
                from .db_connection import get_foreign_keys
                foreign_keys = get_foreign_keys(config, str(datastore.id))
                
                for fk in foreign_keys:
                    relationships.append({
                        "from_table": fk['table_name'],
                        "from_column": fk['column_name'],
                        "to_table": fk['referenced_table'],
                        "to_column": fk['referenced_column'],
                        "description": f"{fk['table_name']}.{fk['column_name']} → {fk['referenced_table']}.{fk['referenced_column']}",
                    })
            except Exception as e:
                logger.warning(f"Failed to get foreign keys: {e}")
            
            schema_source = "live_database"
            logger.info(f"💾 Schema fetched from live database ({len(tables_data)} tables, {len(relationships)} relationships)")
            
            # Cache in Redis for 1 hour
            cache.set(schema_cache_key, {
                "tables": tables_data,
                "relationships": relationships,
            }, timeout=3600)
            
            # Also update datastore metadata for persistent storage
            try:
                if datastore.metadata is None:
                    datastore.metadata = {}
                datastore.metadata["tables"] = tables_data
                datastore.metadata["relationships"] = relationships
                datastore.metadata["schema_cached_at"] = datetime.now().isoformat()
                datastore.save(update_fields=["metadata"])
                logger.info(f"✅ Schema saved to datastore metadata for future use")
            except Exception as save_err:
                logger.warning(f"Failed to save schema to metadata: {save_err}")
        
        logger.info(f"Schema source: {schema_source} | Tables: {len(tables_data)} | Relationships: {len(relationships)}")
        
        context = {
            "question": question,
            "datastore": str(datastore.id),
            "datastore_name": datastore.name,
            "db_type": datastore.db_type,
            "is_online": True,
            "dml_enabled": True,
            "metadata": {
                "tables": tables_data,
                "relationships": relationships,
            },
            "top_matches": [],
            "related": [],
            "llm_provider": llm_provider,
            "schema_source": schema_source,  # Track where schema came from
        }
        
        # Get AI to generate SQL for the online database
        plan = _plan_operation(context, llm_provider=llm_provider)
        operation.llm_plan = plan

        
        # Execute query on online database
        results: Dict[str, object] = {}
        sql_statements = plan.get("sql")
        if isinstance(sql_statements, str):
            sql_statements = [sql_statements]
        
        dml_executed = False
        dml_results = []
        select_results = []
        
        if sql_statements:
            for sql in sql_statements:
                sql_stripped = sql.strip().upper()
                
                # Handle SELECT statements (read operations)
                # Use SQLite mirror if available for MUCH faster queries
                if sql_stripped.startswith("SELECT"):
                    try:
                        if FAST_CACHE_AVAILABLE:
                            # Try fast query (SQLite mirror first, then online)
                            query_result = execute_fast_query(datastore, sql, limit=1000)
                            source = query_result.get('source', 'unknown')
                            query_time = query_result.get('query_time_ms', 'N/A')
                            logger.info(f"Query executed via {source} in {query_time}ms")
                        else:
                            query_result = execute_query(config, sql, str(datastore.id))
                        
                        select_results.extend(query_result.get("rows", []))
                        
                        # Track query source in results
                        if 'query_source' not in results:
                            results['query_source'] = query_result.get('source', 'online')
                            
                    except Exception as e:
                        logger.warning(f"SELECT query failed: {e}")
                        results["error"] = str(e)
                
                # Handle DML statements (write operations)
                # DML always goes to the live database (can't write to mirror)
                elif sql_stripped.startswith(("INSERT", "UPDATE", "DELETE")):
                    try:
                        dml_result = execute_dml(config, sql, str(datastore.id))
                        dml_results.append(dml_result)
                        if dml_result.get("success"):
                            dml_executed = True
                            logger.info(f"DML executed on online database: {dml_result}")
                            
                            # Invalidate all caches after successful DML
                            if FAST_CACHE_AVAILABLE:
                                invalidate_datastore_cache(str(datastore.id))
                                # Schedule background mirror refresh
                                schedule_mirror_refresh(datastore, delay_seconds=5)
                        else:
                            logger.warning(f"DML failed: {dml_result.get('error')}")
                            results["dml_error"] = dml_result.get("error")
                    except Exception as e:
                        logger.exception(f"DML execution failed: {e}")
                        results["dml_error"] = str(e)
                
                else:
                    # Block DDL and other dangerous statements
                    logger.warning(f"Blocked statement for online database: {sql[:50]}...")
                    results["blocked_statement"] = f"Statement type not allowed: {sql_stripped.split()[0]}"
            
            # Combine results
            results["primary_sql"] = select_results
            
            if dml_results:
                results["dml_operations"] = dml_results
                total_affected = sum(r.get("affected_rows", 0) for r in dml_results if r.get("success"))
                results["total_affected_rows"] = total_affected
        
        # Generate appropriate commentary
        if dml_executed:
            affected = results.get("total_affected_rows", 0)
            results["commentary"] = plan.get("commentary", f"DML operation completed. {affected} row(s) affected.")
        else:
            source = results.get('query_source', 'online')
            if source == 'sqlite_mirror':
                results["commentary"] = plan.get("commentary", "Query executed instantly from local cache.")
            else:
                results["commentary"] = plan.get("commentary", "Query executed on online database.")
        
        operation.response_payload = results
        operation.status = OperationLog.STATUS_SUCCESS
        operation.save(update_fields=["llm_plan", "response_payload", "status"])
        
        response = {
            "plan": plan,
            "results": results,
            "from_cache": False,
        }
        
        # =======================================================================
        # CACHE THE RESULT (only for SELECT queries, not DML)
        # =======================================================================
        if not dml_executed:
            # Cache for 10 minutes
            cache.set(cache_key, response, timeout=600)
            logger.info(f"✓ Cached query result: {cache_key}")
        else:
            # DML was executed - invalidate any cached queries for this datastore
            # This ensures subsequent queries get fresh data
            cache.delete_pattern(f"online_query:{datastore.id}:*")
            # Also invalidate schema cache (structure might have changed)
            cache.delete(f"schema_cache:{datastore.id}")
            logger.info(f"✓ Invalidated query + schema cache after DML for datastore: {datastore.id}")
        
        return response
        
    except Exception as exc:
        logger.exception("Failed to run online database query")
        operation.status = OperationLog.STATUS_FAILED
        operation.error_message = str(exc)
        operation.save(update_fields=["status", "error_message"])
        raise



def _validate_plan_tables(
    datastore: DataStore, plan: Dict[str, object], related_ids: Sequence[str]
) -> None:
    """Validate that all tables referenced in the plan actually exist."""
    import re
    
    # Get available tables in the primary datastore
    db_path = Path(datastore.db_file.path)
    available_tables = set()
    
    with sqlite_connection(db_path) as conn:
        from .sqlite_inspector import list_tables
        available_tables = set(list_tables(conn))
    
    # Get available tables in related datastores
    related_tables = {}
    for related_id in related_ids:
        try:
            related = DataStore.objects.get(id=related_id)
            related_path = Path(related.db_file.path)
            with sqlite_connection(related_path) as conn:
                from .sqlite_inspector import list_tables
                related_tables[str(related.id)] = set(list_tables(conn))
        except DataStore.DoesNotExist:
            continue
    
    # Extract table names from SQL statements
    sql_statements = plan.get("sql")
    if isinstance(sql_statements, str):
        sql_statements = [sql_statements]
    
    if sql_statements:
        for sql in sql_statements:
            # Simple regex to find table references (FROM, JOIN, INSERT INTO, UPDATE, DELETE FROM)
            table_patterns = [
                r'FROM\s+["\']?([a-zA-Z_][a-zA-Z0-9_]*)["\']?',
                r'JOIN\s+["\']?([a-zA-Z_][a-zA-Z0-9_]*)["\']?',
                r'INTO\s+["\']?([a-zA-Z_][a-zA-Z0-9_]*)["\']?',
                r'UPDATE\s+["\']?([a-zA-Z_][a-zA-Z0-9_]*)["\']?',
                r'DELETE\s+FROM\s+["\']?([a-zA-Z_][a-zA-Z0-9_]*)["\']?',
            ]
            
            found_tables = set()
            for pattern in table_patterns:
                matches = re.findall(pattern, sql, re.IGNORECASE)
                found_tables.update(matches)
            
            # Filter out SQL keywords and CTEs
            sql_keywords = {'SELECT', 'WHERE', 'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL'}
            found_tables = {t for t in found_tables if t.upper() not in sql_keywords}
            
            # Check if all found tables exist (excluding temp tables/CTEs)
            for table in found_tables:
                if table.upper() in {'VALUES'}:
                    continue
                if table not in available_tables:
                    # Check if it's a known CTE or temporary table pattern
                    if not any(cte in sql.upper() for cte in ['WITH', 'AS (']):
                        raise ValueError(
                            f"Table '{table}' referenced in SQL does not exist in the database. "
                            f"Available tables: {', '.join(sorted(available_tables))}"
                        )


def _build_context(
    datastore: DataStore, question: str, related_ids: Sequence[str]
) -> Dict[str, object]:
    top_matches = embedding_manager.similarity_search(
        datastore.embedding_collection, question, top_k=5
    )
    related_metadata = []
    related_datastores = []  # For ATTACH DATABASE
    
    for datastore_id in related_ids:
        try:
            related = DataStore.objects.get(id=datastore_id)
            related_metadata.append({
                "datastore": str(related.id),
                "metadata": related.metadata,
            })
            # Add database info for ATTACH DATABASE
            related_datastores.append({
                "id": str(related.id),
                "name": related.name,
                "db_path": related.db_file.path,
                "tables": [t.get("table_name") for t in related.metadata.get("tables", [])],
            })
        except DataStore.DoesNotExist:
            continue

    return {
        "question": question,
        "datastore": str(datastore.id),
        "datastore_name": datastore.name,
        "datastore_path": datastore.db_file.path,
        "metadata": datastore.metadata,
        "top_matches": top_matches,
        "related": related_metadata,
        "related_datastores": related_datastores,  # For ATTACH DATABASE
    }


def _plan_operation(context: Dict[str, object], llm_provider: str = "gemini") -> Dict[str, object]:
    """Generate SQL plan using the specified LLM provider.
    
    Args:
        context: The query context including question, metadata, etc.
        llm_provider: Which LLM to use ('gemini', 'groq', 'huggingface', 'openrouter')
    
    Returns:
        Plan dictionary with SQL and commentary
    """
    logger.info(f"Using LLM provider: {llm_provider}")
    
    # Add provider info to context for prompt customization
    context["llm_provider"] = llm_provider
    
    # Map string provider to LLMProvider enum
    provider_map = {
        "gemini": LLMProvider.GEMINI,
        "groq": LLMProvider.GROQ,
        "huggingface": LLMProvider.HUGGINGFACE,
        "openrouter": LLMProvider.OPENROUTER,
    }
    
    selected_provider = provider_map.get(llm_provider.lower())
    
    # For Gemini, use the existing GeminiClient which has specialized prompt building
    # For other providers, use the LLMManager with the same prompt
    if selected_provider == LLMProvider.GEMINI or selected_provider is None:
        # Use existing Gemini client for backwards compatibility
        try:
            client = GeminiClient()
            response = client.plan_operation(context)
            plan = response.parsed if response.parsed else {}
            if not isinstance(plan, dict) or "sql" not in plan:
                plan = _parse_plan_text(response.raw_text)
        except Exception as e:
            logger.error(f"Gemini API failed: {e}")
            raise
    else:
        # Use LLMManager for other providers (Groq, HuggingFace, OpenRouter)
        try:
            llm_manager = get_llm_manager()
            
            # Build the system prompt (same as GeminiClient._build_prompt)
            system_prompt = _build_llm_prompt(context)
            
            # Create user message with EXPLICIT JSON formatting instructions
            question = context.get('question', '')
            user_message = f"""Question: {question}

IMPORTANT: You MUST respond with ONLY valid JSON (no markdown, no code blocks, no JavaScript).
The JSON must have this EXACT structure:
{{
  "action": "description of what the query does",
  "sql": ["YOUR SQL QUERY HERE"],
  "needs_confirmation": false,
  "commentary": "brief explanation"
}}

CRITICAL: The "sql" value MUST be a JSON array with a single SQL string. Do NOT use string concatenation with + operators. Put all SQL in ONE string."""
            
            # Create messages for the LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content=system_prompt),
                Message(role=MessageRole.USER, content=user_message)
            ]
            
            # Configure the LLM call
            config = LLMConfig(
                temperature=0.2,  # Lower temperature for more deterministic SQL generation
                max_tokens=2048,  # Reduce max tokens to avoid response truncation issues
            )
            
            # Call the selected provider
            logger.info(f"Calling LLM provider: {selected_provider.value}")
            response = llm_manager.chat(
                messages=messages,
                config=config,
                provider=selected_provider,
                fallback=False,  # Don't fallback to other providers - respect user's choice
            )
            
            # Parse the response
            raw_text = response.content
            print(f"[DEBUG] LLM response from {selected_provider.value}: {raw_text[:500] if raw_text else 'EMPTY'}", flush=True)
            
            # Handle empty response
            if not raw_text or not raw_text.strip():
                raise RuntimeError(f"Empty response from {selected_provider.value}")
            
            plan = response.to_json()
            print(f"[DEBUG] Parsed plan: sql={plan.get('sql')}, keys={list(plan.keys())}", flush=True)
            
            if not isinstance(plan, dict) or "sql" not in plan:
                print(f"[DEBUG] No SQL in plan, trying _parse_plan_text", flush=True)
                logger.warning(f"No SQL in parsed JSON, trying _parse_plan_text...")
                plan = _parse_plan_text(raw_text)
                print(f"[DEBUG] After _parse_plan_text: sql={plan.get('sql')}", flush=True)
                
                # If still no SQL, raise an error with helpful message
                if not plan.get("sql"):
                    raise RuntimeError(f"LLM returned invalid response without SQL. Raw: {raw_text[:200]}...")
                
        except Exception as e:
            logger.error(f"{llm_provider} API failed: {e}")
            raise RuntimeError(f"LLM provider '{llm_provider}' failed: {str(e)}")
    
    # Add provider info to the plan for debugging/display
    plan["llm_provider_used"] = llm_provider
    
    return plan


def _build_llm_prompt(payload: Dict[str, Any]) -> str:
    """Build a concise system prompt for LLM providers.
    
    Kept short to avoid hitting token limits on free-tier models.
    """
    # Extract table names only (first 30 tables max)
    tables = []
    metadata = payload.get("metadata", {})
    if isinstance(metadata, dict) and "tables" in metadata:
        tables = [t.get("table_name", "") for t in metadata.get("tables", [])][:30]
    
    table_list = ", ".join(tables) if tables else "Unknown"
    
    # Database-type specific hints (very concise)
    db_type = payload.get("db_type", "sqlite").lower()
    
    if db_type in ("postgres", "postgresql"):
        db_hint = 'PostgreSQL. Use double quotes for table names with capitals: SELECT * FROM "TableName". For row counts use COUNT(*), NOT pg_stat_user_tables.'
    elif db_type == "mysql":
        db_hint = "MySQL. Use backticks for identifiers. Use LIMIT for pagination."
    elif db_type == "mssql":
        db_hint = "SQL Server. Use TOP N instead of LIMIT."
    else:
        db_hint = "SQLite. Standard SQL syntax."

    return f"""You are a {db_type.upper()} SQL expert. Generate SQL queries as JSON.

TABLES: {table_list}
DATABASE: {db_hint}

RESPOND WITH VALID JSON ONLY:
{{"action": "description", "sql": ["SELECT ..."], "commentary": "brief explanation"}}

RULES:
- sql must be an array with ONE string containing the full query
- Quote table names with capitals in PostgreSQL
- Never use pg_stat_user_tables for row counts - use COUNT(*)"""


def _parse_plan_text(raw_text: str) -> Dict[str, object]:
    """Parse LLM response text into a plan dict.
    
    Handles various malformed responses including:
    - Valid JSON
    - JSON with JavaScript-style string concatenation (e.g., "sql": ["SELECT ..." + "UNION ..."])
    - Raw SQL statements in text
    - Markdown code blocks with JSON/SQL
    """
    import re
    
    if not raw_text:
        return {"raw": raw_text}

    cleaned = raw_text.strip()
    
    # Remove markdown code blocks
    if cleaned.startswith("```"):
        segments = []
        for line in cleaned.splitlines():
            if line.startswith("```"):
                continue
            segments.append(line)
        cleaned = "\n".join(segments).strip()

    # Try 1: Parse as valid JSON
    first = cleaned.find("{")
    last = cleaned.rfind("}")
    if first != -1 and last != -1 and last >= first:
        snippet = cleaned[first : last + 1]
        try:
            result = json.loads(snippet)
            if isinstance(result, dict) and "sql" in result:
                return result
        except json.JSONDecodeError:
            pass
    
    # Try 2: Handle JavaScript-style string concatenation in JSON
    # Example: "sql": ["SELECT ..." + "UNION ALL\n" + "SELECT ..."]
    # Convert to valid JSON by removing + operators and joining strings
    try:
        # Remove the + operators between strings
        js_fixed = re.sub(r'"\s*\+\s*"', '', cleaned)
        # Also handle newlines in strings
        js_fixed = re.sub(r'\\n"\s*\+\s*"', '\\n', js_fixed)
        
        first = js_fixed.find("{")
        last = js_fixed.rfind("}")
        if first != -1 and last != -1:
            snippet = js_fixed[first : last + 1]
            try:
                result = json.loads(snippet)
                if isinstance(result, dict) and "sql" in result:
                    print(f"[DEBUG] Successfully parsed JS-style JSON, sql={result.get('sql')}", flush=True)
                    return result
            except json.JSONDecodeError:
                pass
    except Exception as e:
        print(f"[DEBUG] JS-style JSON parsing failed: {e}", flush=True)
    
    # Try 3: Extract SQL directly from the response using regex
    # Look for SELECT, INSERT, UPDATE, DELETE statements
    sql_patterns = [
        r'"sql"\s*:\s*\[\s*"([^"]+(?:\\.[^"]*)*)"',  # "sql": ["SELECT ..."]
        r'"sql"\s*:\s*"([^"]+(?:\\.[^"]*)*)"',  # "sql": "SELECT ..."
        r'(SELECT\s+.+?(?:;|$))',  # Bare SELECT statement
        r'(INSERT\s+INTO\s+.+?(?:;|$))',  # Bare INSERT
        r'(UPDATE\s+.+?(?:;|$))',  # Bare UPDATE
        r'(DELETE\s+FROM\s+.+?(?:;|$))',  # Bare DELETE
    ]
    
    for pattern in sql_patterns:
        matches = re.findall(pattern, cleaned, re.IGNORECASE | re.DOTALL)
        if matches:
            sql_statements = []
            for match in matches:
                # Clean up the SQL - unescape and trim
                sql = match.replace('\\n', ' ').replace('\\t', ' ').replace('\\"', '"').strip()
                if sql and len(sql) > 10:  # Minimum valid SQL length
                    sql_statements.append(sql)
            
            if sql_statements:
                print(f"[DEBUG] Extracted SQL via regex: {sql_statements[0][:100]}...", flush=True)
                return {
                    "sql": sql_statements if len(sql_statements) > 1 else sql_statements[0],
                    "action": "extracted from response",
                    "commentary": "SQL extracted from malformed response",
                }
    
    # Try 4: Look for the raw SQL in text after "sql" keyword
    # This handles cases where the JSON is completely broken
    sql_section_match = re.search(r'"sql"[:\s]+\[?\s*"?([^}\]]+)', cleaned, re.IGNORECASE)
    if sql_section_match:
        sql_text = sql_section_match.group(1).strip()
        # Remove trailing quotes and brackets
        sql_text = re.sub(r'[\"\'\]\}]+$', '', sql_text).strip()
        # Remove JavaScript + operators and join
        sql_text = re.sub(r'"\s*\+\s*"', ' ', sql_text)
        sql_text = sql_text.replace('\\n', ' ').replace('\\"', '"')
        
        if sql_text and 'SELECT' in sql_text.upper():
            print(f"[DEBUG] Extracted SQL from broken JSON: {sql_text[:100]}...", flush=True)
            return {
                "sql": sql_text,
                "action": "extracted from broken response",
                "commentary": "SQL extracted from malformed JSON",
            }

    return {"raw": raw_text}


def _execute_plan(
    datastore: DataStore, plan: Dict[str, object], related_ids: Sequence[str]
) -> Dict[str, object]:
    results: Dict[str, object] = {}
    sql_statements = plan.get("sql")
    if isinstance(sql_statements, str):
        sql_statements = [sql_statements]
    if sql_statements:
        primary_result = execute_statements(
            Path(datastore.db_file.path), sql_statements, fetch_last=True
        )
        results["primary_sql"] = primary_result

    transfers = plan.get("transfer_steps", []) or []
    if transfers:
        related_map = {
            str(obj.id): obj for obj in DataStore.objects.filter(id__in=related_ids)
        }
        transfer_results = []
        for step in transfers:
            outcome = _execute_transfer_step(datastore, related_map, step)
            transfer_results.append(outcome)
        results["transfers"] = transfer_results

    commentary = plan.get("commentary")
    if commentary:
        results["commentary"] = commentary
    return results


def _execute_transfer_step(
    primary: DataStore,
    related_map: Dict[str, DataStore],
    step: Dict[str, object],
) -> Dict[str, object]:
    source_id = step.get("source_datastore") or str(primary.id)
    target_id = step.get("target_datastore") or str(primary.id)
    source_table = step.get("source_table")
    target_table = step.get("target_table")
    filter_sql = step.get("filter_sql")

    logger.info(
        f"Transfer step: source_id={source_id}, target_id={target_id}, "
        f"source_table={source_table}, target_table={target_table}, "
        f"primary_id={primary.id}, step_keys={list(step.keys())}"
    )

    source = related_map.get(source_id) if source_id != str(primary.id) else primary
    target = related_map.get(target_id) if target_id != str(primary.id) else primary

    if not source or not target:
        raise ValueError(
            f"Invalid datastore specified for transfer. "
            f"source_id={source_id}, target_id={target_id}, "
            f"available_related={list(related_map.keys())}"
        )

    transferred = _copy_rows_between_datastores(
        source, target, source_table, target_table, filter_sql
    )
    
    # Reindex the target datastore to update Django models and metadata
    if transferred > 0:
        logger.info(f"Reindexing target datastore {target.id} after transferring {transferred} rows")
        _index_datastore(target, Path(target.db_file.path))
    
    return {
        "source": str(source.id),
        "target": str(target.id),
        "rows_transferred": transferred,
    }


def _copy_rows_between_datastores(
    source: DataStore,
    target: DataStore,
    source_table: str,
    target_table: str,
    filter_sql: str | None,
) -> int:
    """Copy rows from source table to target table, creating the target table if needed."""
    
    # Step 1: Get the source table schema
    with sqlite_connection(Path(source.db_file.path)) as source_conn:
        # Get the CREATE TABLE statement from source
        schema_query = f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{source_table}'"
        schema_result = source_conn.execute(schema_query).fetchone()
        
        if not schema_result or not schema_result['sql']:
            raise ValueError(f"Table '{source_table}' not found in source database")
        
        create_table_sql = schema_result['sql']
        
        # If target table has a different name, replace it in the CREATE statement
        if target_table != source_table:
            # Replace the table name in CREATE TABLE statement
            import re
            create_table_sql = re.sub(
                rf'CREATE\s+TABLE\s+["\']?{re.escape(source_table)}["\']?',
                f'CREATE TABLE IF NOT EXISTS "{target_table}"',
                create_table_sql,
                flags=re.IGNORECASE
            )
        else:
            # Just add IF NOT EXISTS
            create_table_sql = create_table_sql.replace('CREATE TABLE', 'CREATE TABLE IF NOT EXISTS', 1)
        
        # Fetch the data
        query = f"SELECT * FROM '{source_table}'"
        if filter_sql:
            query += f" WHERE {filter_sql}"
        
        rows = source_conn.execute(query).fetchall()
        columns = list(rows[0].keys()) if rows else []

    if not rows:
        logger.info(f"No rows to transfer from {source_table}")
        return 0

    # Step 2: Create the target table and insert rows
    with sqlite_connection(Path(target.db_file.path)) as target_conn:
        # Create the table in target database
        logger.info(f"Creating table '{target_table}' in target database with schema: {create_table_sql[:100]}...")
        target_conn.execute(create_table_sql)
        target_conn.commit()
        
        # IMPORTANT: Delete existing data to prevent duplicates
        # When user says "copy" or "paste", they mean replace, not append
        logger.info(f"Deleting existing data from '{target_table}' to prevent duplicates")
        target_conn.execute(f"DELETE FROM '{target_table}'")
        target_conn.commit()
        
        # Insert the rows
        placeholders = ", ".join([":" + col for col in columns])
        insert_sql = (
            f"INSERT INTO '{target_table}' ({', '.join(columns)}) VALUES ({placeholders})"
        )
        
        logger.info(f"Inserting {len(rows)} rows into '{target_table}'")
        target_conn.executemany(insert_sql, [dict(row) for row in rows])
        target_conn.commit()
    
    return len(rows)

