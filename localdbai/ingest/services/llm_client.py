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
        
        # Extract foreign key relationships for JOINs
        relationships = []
        if isinstance(metadata, dict) and "relationships" in metadata:
            relationships = metadata.get("relationships", [])
        
        # Build relationship instructions for the LLM
        relationship_note = ""
        if relationships:
            rel_descriptions = [r.get("description", "") for r in relationships if r.get("description")]
            relationship_note = (
                "\n\nTABLE RELATIONSHIPS (CRITICAL for JOIN queries):\n"
                "The following foreign key relationships exist between tables:\n"
                + "\n".join(f"  - {desc}" for desc in rel_descriptions[:30]) + "\n"
                "IMPORTANT: When the user asks about data that spans multiple tables, "
                "use these relationships to construct proper JOIN clauses.\n"
                "For example, if user asks about 'contacts for village X', use:\n"
                "SELECT COUNT(*) FROM Contacts c JOIN Village v ON c.VillageId = v.Id WHERE v.Name = 'X'\n"
            )
        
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
                "DO NOT use SQL Server syntax like sys.foreign_keys, sys.tables, OBJECT_NAME(), COL_NAME().\n\n"
                "FOREIGN KEY RELATIONSHIPS (MySQL specific):\n"
                "For foreign key relationships, use INFORMATION_SCHEMA.KEY_COLUMN_USAGE:\n"
                "SELECT TABLE_NAME AS FromTable, COLUMN_NAME AS FromColumn, "
                "REFERENCED_TABLE_NAME AS ToTable, REFERENCED_COLUMN_NAME AS ToColumn "
                "FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE "
                "WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL;\n\n"
                "FUZZY MATCHING for user typos:\n"
                "Use LIKE '%search%' or SOUNDEX(col) = SOUNDEX('term') for partial/phonetic matches.\n"
            )
        elif is_online and db_type in ("postgres", "postgresql"):
            db_assistant = "PostgreSQL database assistant"
            sql_dialect = (
                "Generate PostgreSQL-compatible SQL.\n"
                "PostgreSQL-specific syntax tips:\n"
                "- Use LIMIT clause for row limits\n"
                "- Use || for string concatenation\n"
                "- Use COALESCE() for null handling\n"
                "- Use information_schema for comprehensive metadata\n"
                "- Date functions: NOW(), CURRENT_DATE, TO_CHAR()\n"
                "DO NOT use SQLite-specific syntax.\n\n"
                "CRITICAL - TABLE NAME QUOTING:\n"
                "PostgreSQL is CASE-SENSITIVE for table and column names!\n"
                "- Table/column names with CAPITAL LETTERS MUST be quoted with double quotes\n"
                "- Example: SELECT * FROM \"Agencies\" (NOT: SELECT * FROM Agencies)\n"
                "- Example: SELECT \"FirstName\", \"LastName\" FROM \"Contacts\"\n"
                "- If a table name starts with capital letter, ALWAYS use double quotes\n"
                "- Lowercase table names don't need quotes: SELECT * FROM users\n\n"
                "TABLE ROW COUNTS (IMPORTANT!):\n"
                "WARNING: Do NOT use pg_stat_user_tables.n_live_tup for row counts - statistics are often stale and show 0!\n"
                "For ACCURATE row counts, you MUST use actual COUNT(*) queries:\n"
                "- For a single table: SELECT COUNT(*) FROM \"TableName\"\n"
                "- For listing tables ONLY (without counts): SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'\n"
                "- When user asks for table names AND row counts, use UNION ALL with COUNT(*) for each table (with quoted names)\n"
                "Example for accurate row counts:\n"
                "SELECT 'Agencies' AS table_name, COUNT(*) AS row_count FROM \"Agencies\" UNION ALL\n"
                "SELECT 'Contacts' AS table_name, COUNT(*) AS row_count FROM \"Contacts\";\n\n"
                "FUZZY MATCHING for user typos:\n"
                "Use ILIKE '%search%' for case-insensitive partial matches, or SIMILARITY function.\n"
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
                "- Date functions: GETDATE(), CONVERT(), DATEPART()\n"
                "DO NOT use SQLite-specific syntax or LIMIT clause.\n"
                "DO NOT use MySQL syntax like DATABASE() or table_schema = DATABASE().\n\n"
                "TABLE METADATA (SQL Server specific):\n"
                "For listing tables with row counts, use:\n"
                "SELECT t.name AS TableName, SUM(p.rows) AS NumberOfRecords "
                "FROM sys.tables t INNER JOIN sys.partitions p ON t.object_id = p.object_id "
                "WHERE p.index_id IN (0, 1) GROUP BY t.name ORDER BY NumberOfRecords DESC;\n\n"
                "FOREIGN KEY RELATIONSHIPS (SQL Server specific):\n"
                "For foreign key relationships, use:\n"
                "SELECT "
                "OBJECT_NAME(fk.parent_object_id) AS FromTable, "
                "COL_NAME(fkc.parent_object_id, fkc.parent_column_id) AS FromColumn, "
                "OBJECT_NAME(fk.referenced_object_id) AS ToTable, "
                "COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id) AS ToColumn "
                "FROM sys.foreign_keys fk "
                "INNER JOIN sys.foreign_key_columns fkc ON fk.object_id = fkc.constraint_object_id;\n\n"
                "FUZZY MATCHING (CRITICAL for user searches):\n"
                "When searching for names, places, or text values, users may have spelling mistakes.\n"
                "To handle typos, use these techniques:\n"
                "1. SOUNDEX: Match phonetically similar names\n"
                "   Example: WHERE SOUNDEX(v.Name) = SOUNDEX('Sedbhar')\n"
                "2. LIKE with wildcards: Match partial names\n"
                "   Example: WHERE v.Name LIKE '%Sed%' OR v.Name LIKE '%Shed%'\n"
                "3. DIFFERENCE: Returns similarity score (4=exact, 0=no match)\n"
                "   Example: WHERE DIFFERENCE(v.Name, 'Sedbhar') >= 3\n"
                "BEST PRACTICE: When searching text values, prefer:\n"
                "   WHERE v.Name LIKE '%' + 'search_term' + '%' OR SOUNDEX(v.Name) = SOUNDEX('search_term')\n"
                "This ensures partial matches and phonetic matches are found.\n"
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
                "- For max/min queries, use subqueries or CTEs instead of UNION with ORDER BY\n\n"
                "FUZZY MATCHING for user typos:\n"
                "Use LIKE '%search%' for partial matches: WHERE LOWER(name) LIKE '%' || LOWER('term') || '%'\n"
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
            f"{relationship_note}"
            "CRITICAL RESPONSE FORMAT:\n"
            "You MUST return a JSON object with these keys:\n"
            "  - action: (string) describe what the query does\n"
            "  - sql: (array of strings) ONE OR MORE SQL statements to execute - THIS IS MANDATORY!\n"
            "  - needs_confirmation: (bool) true if query modifies data\n"
            "  - commentary: (string) brief human-readable explanation of results\n\n"
            "IMPORTANT: You MUST ALWAYS generate SQL queries. Never respond with just text!\n"
            "Even for questions about table metadata, row counts, or relationships:\n"
            "  - For table names: Use information_schema or sqlite_master\n"
            "  - For row counts: Generate SELECT COUNT(*) queries\n"
            "  - For relationships: Query foreign key metadata or join related tables\n\n"
            "Example for 'list all tables with row counts':\n"
            "{\n"
            '  "action": "List tables with row counts",\n'
            '  "sql": ["SELECT table_name, table_rows FROM information_schema.tables WHERE table_schema = DATABASE()"],\n'
            '  "needs_confirmation": false,\n'
            '  "commentary": "Showing all tables with their approximate row counts"\n'
            "}\n\n"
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



    def generate_dashboard_config(self, payload: Dict[str, Any]) -> LLMResponse:
        """
        Ask LLM to analyze the schema/data and return a Dashboard configuration.
        """
        tables = payload.get("tables", [])
        user_query = payload.get("user_query", "Analyze the key metrics in this database")
        db_type = payload.get("db_type", "sqlite").lower()
        is_online = payload.get("is_online", False)
        
        # Construct schema summary
        schema_summary = []
        for t in tables:
            columns = t.get("column_details", {})
            # Handle both dict and list formats for column_details
            if isinstance(columns, dict):
                col_list = list(columns.keys())[:20]  # Limit to 20 columns
            elif isinstance(columns, list):
                # If it's a list, extract column names from each item
                col_list = [c.get('name', c) if isinstance(c, dict) else str(c) for c in columns[:20]]
            else:
                col_list = []
            schema_summary.append(f"Table: {t.get('table_name')}\nColumns: {', '.join(col_list)}")
            
        schema_text = "\n\n".join(schema_summary)
        
        # Database-specific SQL instructions
        if is_online and db_type == "mysql":
            sql_dialect = (
                "CRITICAL: Generate MySQL-compatible SQL ONLY.\n"
                "- Use LIMIT clause (e.g., LIMIT 20)\n"
                "- Use CONCAT() for string concatenation\n"
                "- Use DATE_FORMAT() for date formatting\n"
                "- Use IFNULL() or COALESCE() for null handling\n"
                "- DO NOT use SQLite functions like date() or datetime()\n"
            )
        elif is_online and db_type in ("postgres", "postgresql"):
            sql_dialect = (
                "CRITICAL: Generate PostgreSQL-compatible SQL ONLY.\n"
                "- Use LIMIT clause (e.g., LIMIT 20)\n"
                "- Use || for string concatenation\n"
                "- Use TO_CHAR() for date formatting\n"
                "- Use COALESCE() for null handling\n"
                "- DO NOT use SQLite functions\n"
                "IMPORTANT: Table/column names with CAPITAL LETTERS must be quoted with double quotes!\n"
                "- Example: SELECT * FROM \"Agencies\" (NOT: SELECT * FROM Agencies)\n"
                "- Example: SELECT \"FirstName\" FROM \"Contacts\"\n"
            )
        elif is_online and db_type == "mssql":
            sql_dialect = (
                "CRITICAL: Generate Microsoft SQL Server (T-SQL) compatible SQL ONLY.\n"
                "- Use TOP N instead of LIMIT (e.g., SELECT TOP 20 *)\n"
                "- Use + for string concatenation\n"
                "- Use CONVERT() or FORMAT() for date formatting\n"
                "- Use ISNULL() for null handling\n"
                "- DO NOT use SQLite functions or LIMIT clause\n"
            )
        else:
            sql_dialect = (
                "CRITICAL: Generate SQLite-compatible SQL ONLY.\n"
                "- Use LIMIT clause (e.g., LIMIT 20)\n"
                "- Use || for string concatenation\n"
                "- Use date(), datetime(), strftime() for date operations\n"
                "- Use COALESCE() or IFNULL() for null handling\n"
                "- DO NOT use TO_CHAR, DATE_FORMAT, TOP, or other database-specific functions\n"
            )
        
        prompt = (
            f"You are an expert Data Analyst and Dashboard Designer. "
            f"Analyze the following database schema and create a comprehensive dashboard configuration.\n\n"
            f"User Goal: {user_query}\n\n"
            f"Database Type: {db_type.upper()}\n"
            f"{sql_dialect}\n"
            f"Database Schema:\n{schema_text}\n\n"
            "Create a dashboard with 4-6 most important charts/widgets.\n"
            "For each chart, you must provide a VALID SQL query that runs on this database.\n"
            "Return a JSON object with this exact structure:\n"
            "{\n"
            '  "title": "Suggested dashboard title",\n'
            '  "description": "Brief description of insights",\n'
            '  "widgets": [\n'
            "    {\n"
            '      "title": "Chart Title",\n'
            '      "type": "chart type (bar, line, pie, doughnut, area, scatter)",\n'
            '      "description": "What this shows",\n'
            '      "sql": "SELECT ... (Must include specific column names for x and y)",\n'
            '      "x_column": "exact_column_name_from_sql_result_for_x_axis",\n'
            '      "y_column": "exact_column_name_from_sql_result_for_y_axis",\n'
            '      "aggregation": "none (since SQL does aggregation)",\n'
            '      "w": 6, "h": 4  (grid width 1-12, height 1-10)\n'
            "    }\n"
            "  ]\n"
            "}\n"
            "RULES:\n"
            f"1. SQL queries MUST be valid {db_type.upper()} syntax.\n"
            "2. Use aggregate functions (SUM, AVG, COUNT) in SQL where appropriate.\n"
            "3. Limit all queries to top 20 rows.\n"
            "4. Ensure x_column and y_column match exactly the column aliases in your SQL.\n"
            "5. Return ONLY valid JSON, no markdown formatting.\n"
            "6. Test your SQL mentally to ensure it works on the target database type."
        )

        response = self.model.generate_content(prompt)
        text = response.text or ""
        
        # Clean markdown if present
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].strip()
            
        parsed = self._safe_json(text)
        return LLMResponse(raw_text=text, parsed=parsed)

    def _safe_json(self, text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}


gemini_client = GeminiClient()
