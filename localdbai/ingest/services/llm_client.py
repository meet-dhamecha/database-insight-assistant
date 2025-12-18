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
        
        # =======================================================================
        # DATABASE-TYPE SPECIFIC CONFIGURATION
        # =======================================================================
        db_type = payload.get("db_type", "sqlite").lower()
        is_online = payload.get("is_online", False)
        
        if is_online and db_type == "mysql":
            db_assistant = "MySQL database assistant"
            sql_dialect = (
                "Generate MySQL-compatible SQL.\n"
                "MySQL-specific syntax tips:\n"
                "- Use LIMIT clause for row limits (e.g., LIMIT 10)\n"
                "- Use CONCAT() for string concatenation, not ||\n"
                "- Use IFNULL() instead of COALESCE() for better performance\n"
                "- Use `backticks` for identifiers with special characters\n"
                "- Use COUNT(*) for counting rows (very fast with InnoDB)\n"
                "- Use information_schema.tables for table metadata\n"
                "- For table counts: SELECT table_name, table_rows FROM information_schema.tables WHERE table_schema = DATABASE()\n"
                "- Date functions: NOW(), CURDATE(), DATE_FORMAT()\n"
                "DO NOT use SQLite-specific syntax like sqlite_master.\n"
            )
        elif is_online and db_type == "postgres":
            db_assistant = "PostgreSQL database assistant"
            sql_dialect = (
                "Generate PostgreSQL-compatible SQL.\n"
                "PostgreSQL-specific syntax tips:\n"
                "- Use LIMIT clause for row limits\n"
                "- Use || for string concatenation\n"
                "- Use COALESCE() for null handling\n"
                "- Use double quotes for identifiers with special characters\n"
                "- Use pg_catalog.pg_tables for table metadata\n"
                "- Use information_schema for comprehensive metadata\n"
                "- Date functions: NOW(), CURRENT_DATE, TO_CHAR()\n"
                "DO NOT use SQLite-specific syntax.\n"
            )
        elif is_online and db_type == "mssql":
            db_assistant = "Microsoft SQL Server database assistant"
            sql_dialect = (
                "Generate T-SQL (SQL Server) compatible SQL.\n"
                "SQL Server-specific syntax tips:\n"
                "- Use TOP N instead of LIMIT (e.g., SELECT TOP 10 *)\n"
                "- Use + for string concatenation\n"
                "- Use ISNULL() for null handling\n"
                "- Use [brackets] for identifiers with special characters\n"
                "- Use sys.tables for table metadata\n"
                "- Date functions: GETDATE(), CONVERT(), DATEPART()\n"
                "DO NOT use SQLite-specific syntax or LIMIT clause.\n"
            )
        else:
            db_assistant = "SQLite database assistant"
            sql_dialect = (
                "Generate SQLite-compatible SQL.\n"
                "SQLite-specific syntax tips:\n"
                "- Use LIMIT clause for row limits\n"
                "- Use || for string concatenation\n"
                "- Use COALESCE() or IFNULL() for null handling\n"
                "- Use sqlite_master for table metadata\n"
                "CRITICAL SQL SYNTAX RULES:\n"
                "- When using UNION or UNION ALL, ORDER BY must come AFTER ALL unions (at the very end)\n"
                "- WRONG: SELECT * FROM t1 ORDER BY x UNION ALL SELECT * FROM t2\n"
                "- CORRECT: SELECT * FROM t1 UNION ALL SELECT * FROM t2 ORDER BY x\n"
                "- For max/min queries, use subqueries or CTEs instead of UNION with ORDER BY\n"
            )
        
        # Check if there are related databases
        related_dbs = payload.get("related_datastores", [])
        cross_db_note = ""
        if related_dbs and not is_online:  # Cross-DB only for SQLite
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
        
        # DML note for online databases
        dml_note = ""
        if payload.get("dml_enabled"):
            dml_note = (
                "DML ENABLED: You CAN use INSERT, UPDATE, DELETE statements.\n"
                "For data modifications, always confirm with commentary explaining what will change.\n"
            )

        return (
            f"You are an expert {db_assistant} with full query capabilities. "
            "Given metadata and user questions, generate optimal SQL plans.\n"
            f"{sql_dialect}\n"
            f"{dml_note}"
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
