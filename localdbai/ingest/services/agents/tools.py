"""
Tool Registry for Agents.

Provides a centralized registry of tools that agents can use:
- SQL execution
- Schema inspection
- Data profiling
- Embedding search
- Chart generation
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Tool:
    """A tool that agents can use."""
    name: str
    description: str
    function: Callable
    parameters: Dict[str, Any] = field(default_factory=dict)
    category: str = "general"
    requires_confirmation: bool = False
    
    def to_openai_format(self) -> Dict[str, Any]:
        """Convert to OpenAI function calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            }
        }
    
    def execute(self, **kwargs) -> Any:
        """Execute the tool with given arguments."""
        return self.function(**kwargs)


class ToolRegistry:
    """
    Central registry for all agent tools.
    
    Usage:
        registry = ToolRegistry()
        registry.register(Tool(
            name="execute_sql",
            description="Execute SQL query",
            function=my_sql_function,
        ))
        result = registry.execute("execute_sql", sql="SELECT * FROM users")
    """
    
    def __init__(self):
        self._tools: Dict[str, Tool] = {}
        self._categories: Dict[str, List[str]] = {}
    
    def register(self, tool: Tool):
        """Register a tool."""
        self._tools[tool.name] = tool
        
        if tool.category not in self._categories:
            self._categories[tool.category] = []
        if tool.name not in self._categories[tool.category]:
            self._categories[tool.category].append(tool.name)
        
        logger.debug(f"Registered tool: {tool.name} in category: {tool.category}")
    
    def get(self, name: str) -> Optional[Tool]:
        """Get a tool by name."""
        return self._tools.get(name)
    
    def list_tools(self, category: Optional[str] = None) -> List[Tool]:
        """List all tools or filter by category."""
        if category:
            tool_names = self._categories.get(category, [])
            return [self._tools[name] for name in tool_names]
        return list(self._tools.values())
    
    def list_categories(self) -> List[str]:
        """List all tool categories."""
        return list(self._categories.keys())
    
    def execute(self, name: str, **kwargs) -> Any:
        """Execute a tool by name."""
        tool = self.get(name)
        if not tool:
            raise ValueError(f"Tool '{name}' not found")
        return tool.execute(**kwargs)
    
    def to_openai_tools(self, category: Optional[str] = None) -> List[Dict]:
        """Get all tools in OpenAI function calling format."""
        tools = self.list_tools(category)
        return [t.to_openai_format() for t in tools]
    
    def get_tool_descriptions(self, category: Optional[str] = None) -> str:
        """Get formatted descriptions of all tools."""
        tools = self.list_tools(category)
        descriptions = []
        for tool in tools:
            params = ", ".join(tool.parameters.get("required", []))
            descriptions.append(f"- {tool.name}({params}): {tool.description}")
        return "\n".join(descriptions)


# Global registry instance
_global_registry: Optional[ToolRegistry] = None


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry."""
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
        _register_default_tools(_global_registry)
    return _global_registry


def _register_default_tools(registry: ToolRegistry):
    """Register default tools for database operations."""
    
    # SQL Execution Tool
    registry.register(Tool(
        name="execute_sql",
        description="Execute a SQL query against the database and return results",
        function=_execute_sql_tool,
        parameters={
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "SQL query to execute"},
                "datastore_id": {"type": "string", "description": "ID of the datastore"},
            },
            "required": ["sql", "datastore_id"],
        },
        category="database",
    ))
    
    # Schema Inspection Tool
    registry.register(Tool(
        name="get_schema",
        description="Get the schema of a table including columns and types",
        function=_get_schema_tool,
        parameters={
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Name of the table"},
                "datastore_id": {"type": "string", "description": "ID of the datastore"},
            },
            "required": ["table_name", "datastore_id"],
        },
        category="database",
    ))
    
    # Sample Data Tool
    registry.register(Tool(
        name="get_sample_data",
        description="Get sample rows from a table",
        function=_get_sample_data_tool,
        parameters={
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Name of the table"},
                "limit": {"type": "integer", "description": "Number of rows (default 5)"},
                "datastore_id": {"type": "string", "description": "ID of the datastore"},
            },
            "required": ["table_name", "datastore_id"],
        },
        category="database",
    ))
    
    # List Tables Tool
    registry.register(Tool(
        name="list_tables",
        description="List all tables in the database",
        function=_list_tables_tool,
        parameters={
            "type": "object",
            "properties": {
                "datastore_id": {"type": "string", "description": "ID of the datastore"},
            },
            "required": ["datastore_id"],
        },
        category="database",
    ))
    
    # Semantic Search Tool
    registry.register(Tool(
        name="semantic_search",
        description="Search for relevant tables/columns using semantic similarity",
        function=_semantic_search_tool,
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "datastore_id": {"type": "string", "description": "ID of the datastore"},
                "top_k": {"type": "integer", "description": "Number of results (default 5)"},
            },
            "required": ["query", "datastore_id"],
        },
        category="search",
    ))


# Tool implementation functions
def _execute_sql_tool(sql: str, datastore_id: str) -> Dict[str, Any]:
    """Execute SQL query."""
    try:
        from localdbai.ingest.models import DataStore
        from localdbai.ingest.services.sandbox import execute_statements
        from localdbai.ingest.services.db_connection import DatabaseConnectionService
        
        datastore = DataStore.objects.get(id=datastore_id)
        
        if datastore.is_online_database:
            db_service = DatabaseConnectionService(datastore)
            results = db_service.execute_query(sql)
            return {"success": True, "data": results[:100], "row_count": len(results)}
        else:
            db_path = datastore.db_file.path
            results = execute_statements(db_path, [sql])
            return {"success": True, "data": results[0] if results else [], "row_count": len(results[0]) if results else 0}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _get_schema_tool(table_name: str, datastore_id: str) -> Dict[str, Any]:
    """Get table schema."""
    try:
        from localdbai.ingest.models import TableProfile
        
        profile = TableProfile.objects.filter(
            datastore_id=datastore_id,
            table_name=table_name
        ).first()
        
        if profile:
            return {
                "success": True,
                "table_name": table_name,
                "columns": profile.column_details,
                "row_count": profile.row_count,
            }
        return {"success": False, "error": "Table not found"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _get_sample_data_tool(table_name: str, datastore_id: str, limit: int = 5) -> Dict[str, Any]:
    """Get sample data from table."""
    try:
        from localdbai.ingest.models import TableProfile
        
        profile = TableProfile.objects.filter(
            datastore_id=datastore_id,
            table_name=table_name
        ).first()
        
        if profile:
            return {
                "success": True,
                "table_name": table_name,
                "sample_rows": profile.sample_rows[:limit],
            }
        return {"success": False, "error": "Table not found"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _list_tables_tool(datastore_id: str) -> Dict[str, Any]:
    """List all tables."""
    try:
        from localdbai.ingest.models import TableProfile
        
        tables = TableProfile.objects.filter(datastore_id=datastore_id).values(
            'table_name', 'row_count'
        )
        return {
            "success": True,
            "tables": list(tables),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def _semantic_search_tool(query: str, datastore_id: str, top_k: int = 5) -> Dict[str, Any]:
    """Semantic search over schema."""
    try:
        from localdbai.ingest.services.embedding_manager import search_similar
        
        results = search_similar(
            collection_name=f"datastore_{datastore_id}",
            query_text=query,
            top_k=top_k,
        )
        return {
            "success": True,
            "results": results,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
