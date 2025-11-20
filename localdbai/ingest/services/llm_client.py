from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict

import google.generativeai as genai

from django.conf import settings


PROMPT_SYSTEM = (
    "You are an expert SQLite database assistant with full DML capabilities. "
    "Given metadata and user questions, generate SQL plans for SELECT, INSERT, UPDATE, DELETE, and cross-database operations."
)


@dataclass
class LLMResponse:
    raw_text: str
    parsed: Dict[str, Any]


class GeminiClient:
    def __init__(self) -> None:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("Missing GEMINI_API_KEY in environment")
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel(settings.GEMINI_MODEL_NAME)

    def plan_operation(self, payload: Dict[str, Any]) -> LLMResponse:
        content = self._build_prompt(payload)
        response = self.model.generate_content(content)
        text = response.text or ""
        parsed = self._safe_json(text)
        return LLMResponse(raw_text=text, parsed=parsed)

    def _build_prompt(self, payload: Dict[str, Any]) -> str:
        # Extract available tables for explicit instruction
        tables = []
        metadata = payload.get("metadata", {})
        if isinstance(metadata, dict) and "tables" in metadata:
            tables = [t.get("table_name", "") for t in metadata.get("tables", [])]
        
        table_list = ", ".join(f"'{t}'" for t in tables) if tables else "No tables available"
        
        # Check if there are related databases
        related_dbs = payload.get("related_datastores", [])
        cross_db_note = ""
        if related_dbs:
            cross_db_note = (
                "\n\nCROSS-DATABASE OPERATIONS ENABLED:\n"
                "You can use ATTACH DATABASE to work with multiple databases.\n"
                "Example for copying data between databases:\n"
                "1. ATTACH DATABASE '/path/to/other.db' AS other_db;\n"
                "2. CREATE TABLE IF NOT EXISTS main_table AS SELECT * FROM other_db.main_table WHERE 0;\n"
                "3. DELETE FROM main_table;  -- IMPORTANT: Clear existing data to avoid duplicates\n"
                "4. INSERT INTO main_table SELECT * FROM other_db.main_table WHERE ...;\n"
                "5. DETACH DATABASE other_db;\n"
                "CRITICAL: When user says 'copy' or 'paste' a table, they mean REPLACE existing data, not append.\n"
                "Always DELETE existing records before INSERT to prevent duplicates.\n"
                "Use the related_datastores metadata to get the correct database paths.\n"
            )

        
        return (
            f"{PROMPT_SYSTEM}\n"
            "Return a concise JSON plan with keys: "
            "action (describe operation), sql (list of SQL statements), "
            "needs_confirmation (bool), commentary (human readable guidance).\n"
            "If operation involves copying data between databases, include transfer_steps array.\n"
            "Each transfer_step must have these EXACT field names:\n"
            "  - source_datastore: UUID of source database (use datastore IDs from metadata)\n"
            "  - target_datastore: UUID of target database (use datastore IDs from metadata)\n"
            "  - source_table: name of source table\n"
            "  - target_table: name of target table\n"
            "  - filter_sql: optional WHERE clause filter (without 'WHERE' keyword)\n"
            "  - description: human-readable description of the transfer\n"
            "CRITICAL: Never invent, create, or reference tables that do not exist.\n"
            f"Available tables in this database: {table_list}\n"
            "You can use SELECT, INSERT, UPDATE, DELETE, CREATE TABLE, DROP TABLE, ALTER TABLE, "
            "ATTACH DATABASE, DETACH DATABASE, WITH (CTE), and PRAGMA statements.\n"
            "IMPORTANT: When creating new tables, ALWAYS use 'CREATE TABLE IF NOT EXISTS' to avoid errors if the table already exists.\n"
            "For cross-database operations, use ATTACH DATABASE to connect other databases.\n"
            "For any temporary results, use WITH clauses (CTEs) instead of CREATE TABLE.\n"
            "Always reference only the exact table names listed above.\n"
            f"{cross_db_note}"
            f"METADATA: {json.dumps(payload, default=str)}"
        )

    def _safe_json(self, text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}


gemini_client = GeminiClient()
