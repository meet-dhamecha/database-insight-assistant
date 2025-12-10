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
from .sandbox import execute_statements
from .sqlite_inspector import (
    describe_database,
    sample_rows,
    sample_rows,
    sqlite_connection,
)
from .data_profiler import generate_profile, assess_quality



logger = logging.getLogger(__name__)


def ingest_sqlite(uploaded_file) -> DataStore:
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
        datastore.embedding_collection = f"datastore-{datastore.id}"
        datastore.save()
        _index_datastore(datastore, temp_db_path)
    return datastore


def reindex_datastore(datastore: DataStore) -> None:
    db_path = datastore.db_file.path
    _index_datastore(datastore, Path(db_path))


def _index_datastore(datastore: DataStore, db_path: Path) -> None:
    table_entries: List[EmbeddingEntry] = []
    metadata: Dict[str, Any] = {}

    with sqlite_connection(db_path) as conn:
        db_snapshot = describe_database(conn)
        metadata.update(_make_json_safe(db_snapshot))

        collection_name = datastore.embedding_collection
        embedding_manager.delete_collection(collection_name)
        
        # Track which tables actually exist in the database
        actual_table_names = set()

        for table in db_snapshot["tables"]:
            table_name = table["table_name"]
            actual_table_names.add(table_name)
            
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

    datastore.metadata = metadata
    datastore.save(update_fields=["metadata"])
    embedding_manager.upsert_entries(datastore.embedding_collection, table_entries)
    
    # CRITICAL: Clean up stale TableProfile records for tables that no longer exist
    # This prevents the UI from showing non-existent tables
    stale_profiles = TableProfile.objects.filter(datastore=datastore).exclude(
        table_name__in=actual_table_names
    )
    stale_count = stale_profiles.count()
    if stale_count > 0:
        logger.info(f"Removing {stale_count} stale TableProfile records from datastore {datastore.id}")
        stale_profiles.delete()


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
) -> Dict[str, object]:
    if related_ids is None:
        related_ids = []

    # Check if this is an online database
    if datastore.is_online_database:
        return _ask_online_datastore(datastore, question)
    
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


def _ask_online_datastore(datastore: DataStore, question: str) -> Dict[str, object]:
    """Handle queries for online databases using native database connections."""
    from .db_connection import (
        parse_connection_string,
        execute_query,
        list_tables,
        get_table_schema,
    )
    
    operation = OperationLog.objects.create(
        datastore=datastore,
        action="query",
        prompt=question,
        llm_plan={},
    )
    
    try:
        config = parse_connection_string(datastore.connection_string)
        
        # Build context for online database
        tables_data = list_tables(config, str(datastore.id))
        
        context = {
            "question": question,
            "datastore": str(datastore.id),
            "datastore_name": datastore.name,
            "db_type": datastore.db_type,
            "is_online": True,
            "metadata": {
                "tables": tables_data,
            },
            "top_matches": [],  # No embeddings for online databases yet
            "related": [],
        }
        
        # Get AI to generate SQL for the online database
        plan = _plan_operation(context)
        operation.llm_plan = plan
        
        # Execute query on online database
        results: Dict[str, object] = {}
        sql_statements = plan.get("sql")
        if isinstance(sql_statements, str):
            sql_statements = [sql_statements]
        
        if sql_statements:
            # Execute only the last SELECT statement on the online database
            # Combine multiple statements if needed
            combined_results = []
            for sql in sql_statements:
                sql_stripped = sql.strip().upper()
                # Only allow SELECT statements for online databases (read-only)
                if sql_stripped.startswith("SELECT"):
                    try:
                        query_result = execute_query(config, sql, str(datastore.id))
                        combined_results.extend(query_result.get("rows", []))
                    except Exception as e:
                        logger.warning(f"Query failed: {e}")
                        results["error"] = str(e)
                else:
                    logger.warning(f"Skipping non-SELECT statement for online database: {sql[:50]}...")
            
            results["primary_sql"] = combined_results
        
        results["commentary"] = plan.get("commentary", "Query executed on online database.")
        
        operation.response_payload = results
        operation.status = OperationLog.STATUS_SUCCESS
        operation.save(update_fields=["llm_plan", "response_payload", "status"])
        
        return {
            "plan": plan,
            "results": results,
        }
        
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


def _plan_operation(context: Dict[str, object]) -> Dict[str, object]:
    client = GeminiClient()
    response = client.plan_operation(context)
    plan = response.parsed if response.parsed else {}
    if not isinstance(plan, dict) or "sql" not in plan:
        plan = _parse_plan_text(response.raw_text)
    return plan


def _parse_plan_text(raw_text: str) -> Dict[str, object]:
    if not raw_text:
        return {"raw": raw_text}

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        segments = []
        for line in cleaned.splitlines():
            if line.startswith("```"):
                continue
            segments.append(line)
        cleaned = "\n".join(segments).strip()

    first = cleaned.find("{")
    last = cleaned.rfind("}")
    if first != -1 and last != -1 and last >= first:
        snippet = cleaned[first : last + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError:
            pass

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

