"""
SQL Agent - Specialized agent for database queries.

This agent is responsible for:
- Converting natural language to SQL
- Optimizing queries
- Executing queries safely
- Explaining query results
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

from .base import AgentContext, AgentResponse, AgentStatus, AgentType, BaseAgent
from .llm_providers import LLMConfig, LLMProvider, Message, MessageRole
from .tools import get_tool_registry

logger = logging.getLogger(__name__)


class SQLAgent(BaseAgent):
    """
    SQL Agent for database query generation and execution.
    
    Capabilities:
    - Natural language to SQL conversion
    - Query optimization suggestions
    - Cross-database queries
    - Query explanation
    - Error recovery with self-correction
    """
    
    agent_type = AgentType.SQL
    agent_name = "SQLAgent"
    
    def __init__(self, provider: Optional[LLMProvider] = None):
        super().__init__(provider=provider)
        self._register_tools()
    
    def _register_tools(self):
        """Register SQL-specific tools."""
        registry = get_tool_registry()
        
        # Register tools from global registry
        for tool in registry.list_tools("database"):
            self.register_tool(tool.name, tool.function, tool.description)
    
    def get_system_prompt(self, context: AgentContext) -> str:
        """Get the SQL agent's system prompt."""
        
        # Database-specific syntax
        db_syntax = self._get_db_syntax(context.db_type, context.is_online)
        
        # Available tables
        tables_info = self._format_tables_info(context)
        
        return f"""You are an expert SQL Agent. Your ONLY task is to convert user questions to SQL queries.

DATABASE TYPE: {context.db_type.upper()}
{db_syntax}

AVAILABLE TABLES:
{tables_info}

{f"RELATIONSHIPS:" + chr(10) + self._format_relationships(context) if context.relationships else ""}

CRITICAL INSTRUCTIONS:
1. You MUST respond ONLY with a valid JSON object. No explanations, no markdown, no prose.
2. For "overview" or "all tables" requests, use UNION ALL to combine counts from all tables.
3. Always use correct syntax for {context.db_type.upper()}.

REQUIRED JSON FORMAT (respond with ONLY this, nothing else):
{{
    "action": "what the query does",
    "sql": ["SELECT ... FROM ..."],
    "explanation": "brief explanation",
    "tables_used": ["table1"],
    "needs_confirmation": false
}}

DO NOT include any text before or after the JSON. Start with {{ and end with }}.
"""


    def execute(self, context: AgentContext) -> AgentResponse:
        """Execute SQL generation and query."""
        self.clear_steps()
        start_time = time.time()
        self.status = AgentStatus.THINKING
        
        try:
            # Step 1: Analyze the query
            self.add_step("thought", f"Analyzing query: {context.query}")
            
            # Step 2: Generate SQL plan
            plan = self._generate_sql_plan(context)
            
            if not plan.get("sql"):
                return self.create_response(
                    success=False,
                    result=None,
                    error="Failed to generate SQL query",
                    execution_time=time.time() - start_time,
                )
            
            self.add_step("action", f"Generated SQL: {plan['sql']}")
            
            # Step 3: Execute the query
            self.status = AgentStatus.EXECUTING
            results = self._execute_query(context, plan)
            
            # Step 4: Generate analysis
            if results.get("success"):
                analysis = self._analyze_results(context, plan, results)
                results["analysis"] = analysis
            
            self.add_step("observation", f"Query returned {results.get('row_count', 0)} rows")
            
            return self.create_response(
                success=results.get("success", False),
                result={
                    "plan": plan,
                    "results": results,
                },
                error=results.get("error"),
                execution_time=time.time() - start_time,
            )
            
        except Exception as e:
            logger.error(f"SQL Agent error: {e}")
            return self.create_response(
                success=False,
                result=None,
                error=str(e),
                execution_time=time.time() - start_time,
            )
        finally:
            self.status = AgentStatus.COMPLETED
    
    def _generate_sql_plan(self, context: AgentContext) -> Dict[str, Any]:
        """Generate SQL plan using LLM."""
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=context.query),
        ]
        
        # Add conversation context if available
        if context.conversation_history:
            history_context = self._format_conversation_context(context)
            if history_context:
                messages.insert(1, Message(
                    role=MessageRole.SYSTEM,
                    content=f"Previous conversation context:\n{history_context}"
                ))
        
        response = self.chat(messages, LLMConfig(temperature=0.3))
        logger.info(f"SQL Agent LLM Response: {response.content[:500]}")
        plan = self.parse_json_response(response.content)
        
        # Validate the plan
        if "sql" in plan and isinstance(plan["sql"], str):
            plan["sql"] = [plan["sql"]]
        
        # Log if no SQL was generated
        if not plan.get("sql"):
            logger.warning(f"SQL Agent failed to generate SQL. Raw response: {response.content[:1000]}")
        
        return plan

    
    def _execute_query(self, context: AgentContext, plan: Dict) -> Dict[str, Any]:
        """Execute the generated SQL query."""
        sql_statements = plan.get("sql", [])
        if not sql_statements:
            return {"success": False, "error": "No SQL to execute"}
        
        try:
            # Use the execute_sql tool
            result = self.execute_tool(
                "execute_sql",
                sql=sql_statements[0],  # Execute first statement
                datastore_id=context.datastore_id,
            )
            
            if result.success:
                return {
                    "success": True,
                    "data": result.result.get("data", []),
                    "row_count": result.result.get("row_count", 0),
                    "sql_executed": sql_statements[0],
                }
            else:
                # Try self-correction
                return self._try_self_correction(context, plan, result.error)
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _try_self_correction(
        self,
        context: AgentContext,
        original_plan: Dict,
        error: str,
        attempts: int = 0,
    ) -> Dict[str, Any]:
        """Try to correct a failed SQL query."""
        if attempts >= 2:
            return {"success": False, "error": f"Failed after {attempts} correction attempts: {error}"}
        
        self.add_step("thought", f"Query failed, attempting correction. Error: {error}")
        
        correction_prompt = f"""The previous SQL query failed with this error:
ERROR: {error}

Original query:
{original_plan.get('sql', [''])[0]}

Please fix the query. Consider:
1. Check table and column names
2. Verify SQL syntax for {context.db_type}
3. Handle NULL values if needed
4. Check JOIN conditions

Respond with the corrected JSON plan.
"""
        
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=correction_prompt),
        ]
        
        response = self.chat(messages, LLMConfig(temperature=0.2))
        new_plan = self.parse_json_response(response.content)
        
        if new_plan.get("sql"):
            self.add_step("action", f"Corrected SQL: {new_plan['sql']}")
            
            result = self.execute_tool(
                "execute_sql",
                sql=new_plan["sql"][0] if isinstance(new_plan["sql"], list) else new_plan["sql"],
                datastore_id=context.datastore_id,
            )
            
            if result.success:
                return {
                    "success": True,
                    "data": result.result.get("data", []),
                    "row_count": result.result.get("row_count", 0),
                    "sql_executed": new_plan["sql"][0] if isinstance(new_plan["sql"], list) else new_plan["sql"],
                    "was_corrected": True,
                }
            else:
                return self._try_self_correction(context, new_plan, result.error, attempts + 1)
        
        return {"success": False, "error": error}
    
    def _analyze_results(self, context: AgentContext, plan: Dict, results: Dict) -> str:
        """Generate analysis of query results."""
        if not results.get("data"):
            return "No results found for this query."
        
        data = results["data"]
        row_count = results.get("row_count", len(data))
        
        # Simple analysis
        analysis = f"Query returned {row_count} rows."
        
        if row_count > 0 and isinstance(data[0], dict):
            columns = list(data[0].keys())
            analysis += f" Columns: {', '.join(columns[:5])}"
            if len(columns) > 5:
                analysis += f" and {len(columns) - 5} more."
        
        return analysis
    
    def _get_db_syntax(self, db_type: str, is_online: bool) -> str:
        """Get database-specific syntax instructions."""
        syntax_map = {
            "sqlite": """
            SQLite Syntax:
- Use LIMIT for row limits
- Use || for string concatenation
- Use COALESCE() or IFNULL() for nulls
- Date functions: date(), datetime(), strftime()
""",
            "postgresql": """
PostgreSQL Syntax:
- Use LIMIT for row limits
- Use || for string concatenation
- Use COALESCE() for nulls
- Date functions: NOW(), CURRENT_DATE, TO_CHAR()
- Use ILIKE for case-insensitive matching
""",
            "mysql": """
MySQL Syntax:
- Use LIMIT for row limits
- Use CONCAT() for string concatenation
- Use IFNULL() for nulls
- Date functions: NOW(), CURDATE(), DATE_FORMAT()
- Use `backticks` for identifiers
""",
            "mssql": """
SQL Server (T-SQL) Syntax:
- Use TOP N instead of LIMIT
- Use + for string concatenation
- Use ISNULL() for nulls
- Date functions: GETDATE(), CONVERT(), FORMAT()
- Use [brackets] for identifiers
""",
        }
        return syntax_map.get(db_type, syntax_map["sqlite"])
    
    def _format_tables_info(self, context: AgentContext) -> str:
        """Format table information for the prompt."""
        if not context.table_metadata:
            if context.available_tables:
                return "\n".join(f"- {t}" for t in context.available_tables)
            return "No table information available."
        
        lines = []
        for table_name, info in context.table_metadata.items():
            columns = info.get("columns", [])
            col_str = ", ".join(columns[:30])
            if len(columns) > 30:
                col_str += f", ... ({len(columns) - 30} more)"
            lines.append(f"- {table_name} ({info.get('row_count', '?')} rows): {col_str}")
        return "\n".join(lines)
    
    def _format_relationships(self, context: AgentContext) -> str:
        """Format relationship information."""
        if not context.relationships:
            return ""
        
        lines = []
        for rel in context.relationships[:10]:
            desc = rel.get("description", f"{rel.get('from_table')}.{rel.get('from_column')} -> {rel.get('to_table')}.{rel.get('to_column')}")
            lines.append(f"- {desc}")
        return "\n".join(lines)
    
    def _format_conversation_context(self, context: AgentContext) -> str:
        """Format recent conversation for context."""
        if not context.conversation_history:
            return ""
        
        recent = context.conversation_history[-3:]
        lines = []
        for msg in recent:
            role = msg.get("role", "unknown").upper()
            content = msg.get("content", "")[:200]
            lines.append(f"{role}: {content}")
        return "\n".join(lines)
