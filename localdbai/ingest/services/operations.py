from __future__ import annotations

import base64
import json
import logging
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Sequence

from django.conf import settings
from django.db import transaction

from ..models import DataStore, OperationLog, TableProfile

from . import storage
from .embedding_manager import EmbeddingEntry, embedding_manager
from .llm_client import GeminiClient
from .sandbox import execute_statements
from .sqlite_inspector import (
    describe_database,
    sample_rows,
    sqlite_connection,
)


logger = logging.getLogger(__name__)


def ingest_sqlite(uploaded_file) -> DataStore:
    storage.ensure_storage_dirs()
    name = Path(uploaded_file.name).stem
    datastore = DataStore(
        name=name,
        original_filename=uploaded_file.name,
        embedding_collection=f"datastore-{uploaded_file.name}-{uploaded_file.size}",
    )
    temp_path = Path(settings.MEDIA_ROOT) / "databases" / f"{datastore.id}.sqlite"
    size = storage.write_uploaded_file(temp_path, uploaded_file)
    checksum = storage.compute_checksum(temp_path)

    with transaction.atomic():
        datastore.file_size = size
        datastore.db_file.name = f"databases/{temp_path.name}"
        datastore.checksum = checksum
        datastore.embedding_collection = f"datastore-{datastore.id}"
        datastore.save()
        _index_datastore(datastore, temp_path)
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

        for table in db_snapshot["tables"]:
            table_name = table["table_name"]
            sample = _make_json_safe(sample_rows(conn, table_name, limit=3))
            profile, _created = TableProfile.objects.update_or_create(
                datastore=datastore,
                table_name=table_name,
                defaults={
                    "schema_sql": table.get("schema_sql", ""),
                    "column_details": _make_json_safe(table.get("columns", [])),
                    "row_count": table.get("row_count", 0),
                    "sample_rows": sample,
                },
            )

            summary_text = _format_table_summary(table_name, table, sample)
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


def _format_table_summary(table_name: str, table: dict, sample: List[dict]) -> str:
    columns = ", ".join(
        f"{col['name']} ({col['type']})" for col in table.get("columns", [])
    )
    summary = (
        f"Table {table_name} with columns: {columns}. "
        f"Approximate rows: {table.get('row_count', 0)}."
    )
    if sample:
        summary += f" Sample rows: {sample}."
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
        results = _execute_plan(datastore, plan, related_ids)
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


def _build_context(
    datastore: DataStore, question: str, related_ids: Sequence[str]
) -> Dict[str, object]:
    top_matches = embedding_manager.similarity_search(
        datastore.embedding_collection, question, top_k=5
    )
    related_metadata = []
    for datastore_id in related_ids:
        try:
            related = DataStore.objects.get(id=datastore_id)
            related_metadata.append({
                "datastore": str(related.id),
                "metadata": related.metadata,
            })
        except DataStore.DoesNotExist:
            continue

    return {
        "question": question,
        "datastore": str(datastore.id),
        "metadata": datastore.metadata,
        "top_matches": top_matches,
        "related": related_metadata,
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

    source = related_map.get(source_id) if source_id != str(primary.id) else primary
    target = related_map.get(target_id) if target_id != str(primary.id) else primary

    if not source or not target:
        raise ValueError("Invalid datastore specified for transfer")

    transferred = _copy_rows_between_datastores(
        source, target, source_table, target_table, filter_sql
    )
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
    query = f"SELECT * FROM '{source_table}'"
    if filter_sql:
        query += f" WHERE {filter_sql}"

    with sqlite_connection(Path(source.db_file.path)) as source_conn:
        rows = source_conn.execute(query).fetchall()
        columns = list(rows[0].keys()) if rows else []

    if not rows:
        return 0

    placeholders = ", ".join([":" + col for col in columns])
    insert_sql = (
        f"INSERT INTO '{target_table}' ({', '.join(columns)}) VALUES ({placeholders})"
    )

    with sqlite_connection(Path(target.db_file.path)) as target_conn:
        target_conn.executemany(insert_sql, [dict(row) for row in rows])
        target_conn.commit()
    return len(rows)

