"""
Reporter Agent - Specialized agent for generating reports and dashboards.

This agent is responsible for:
- Report generation
- Dashboard configuration
- Data visualization recommendations
- Export formatting
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

from .base import AgentContext, AgentResponse, AgentStatus, AgentType, BaseAgent
from .llm_providers import LLMConfig, LLMProvider, Message, MessageRole

logger = logging.getLogger(__name__)


class ReporterAgent(BaseAgent):
    """
    Reporter Agent for report and dashboard generation.
    
    Capabilities:
    - Generate dashboard configurations
    - Create report templates
    - Recommend visualizations
    - Format data for export
    """
    
    agent_type = AgentType.REPORTER
    agent_name = "ReporterAgent"
    
    def __init__(self, provider: Optional[LLMProvider] = None):
        super().__init__(provider=provider)
    
    def get_system_prompt(self, context: AgentContext) -> str:
        """Get the Reporter agent's system prompt."""
        return f"""You are an expert Report and Dashboard Designer Agent.

DATABASE: {context.datastore_name or 'Unknown'}
TYPE: {context.db_type.upper()}

AVAILABLE TABLES:
{chr(10).join(f"- {t}" for t in context.available_tables)}

YOUR CAPABILITIES:
1. Design intuitive dashboards
2. Create comprehensive reports
3. Recommend appropriate visualizations
4. Generate SQL for dashboard widgets

RESPONSE FORMAT for Dashboard:
{{
    "title": "Dashboard title",
    "description": "Dashboard description",
    "widgets": [
        {{
            "title": "Widget title",
            "type": "bar|line|pie|doughnut|area|stat_card|table",
            "description": "What this shows",
            "sql": "SELECT ... query for this widget",
            "x_column": "column for x-axis",
            "y_column": "column for y-axis",
            "w": 6,
            "h": 4
        }}
    ]
}}

CHART TYPES:
- bar: Categorical comparisons
- line: Trends over time
- pie/doughnut: Part-to-whole relationships
- area: Volume over time
- stat_card: Single KPI values
- table: Detailed data views

RULES:
1. Create 4-6 widgets per dashboard
2. Use appropriate chart types for data
3. Include at least one KPI stat_card
4. SQL must be valid for {context.db_type}
5. Limit queries to 20-100 rows for charts
"""

    def execute(self, context: AgentContext) -> AgentResponse:
        """Execute report/dashboard generation."""
        self.clear_steps()
        start_time = time.time()
        self.status = AgentStatus.THINKING
        
        try:
            # Determine if this is a dashboard or report request
            is_dashboard = any(word in context.query.lower() for word in ["dashboard", "chart", "visual", "widget"])
            
            if is_dashboard:
                result = self._generate_dashboard(context)
            else:
                result = self._generate_report(context)
            
            return self.create_response(
                success=True,
                result=result,
                execution_time=time.time() - start_time,
            )
            
        except Exception as e:
            logger.error(f"Reporter Agent error: {e}")
            return self.create_response(
                success=False,
                result=None,
                error=str(e),
                execution_time=time.time() - start_time,
            )
        finally:
            self.status = AgentStatus.COMPLETED
    
    def _generate_dashboard(self, context: AgentContext) -> Dict[str, Any]:
        """Generate dashboard configuration."""
        self.add_step("thought", f"Generating dashboard for: {context.query}")
        
        # Build context about the data
        schema_info = self._get_schema_summary(context)
        
        prompt = f"""Create a dashboard based on this request:
REQUEST: {context.query}

SCHEMA INFORMATION:
{schema_info}

Design an insightful dashboard with:
1. KPI cards for key metrics
2. Charts showing important trends
3. Tables for detailed views

Return the dashboard configuration as JSON.
"""
        
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=prompt),
        ]
        
        response = self.chat(messages, LLMConfig(temperature=0.6))
        dashboard = self.parse_json_response(response.content)
        
        # Validate widgets
        if "widgets" in dashboard:
            dashboard["widgets"] = self._validate_widgets(dashboard["widgets"], context)
        
        self.add_step("action", f"Generated dashboard with {len(dashboard.get('widgets', []))} widgets")
        return dashboard
    
    def _generate_report(self, context: AgentContext) -> Dict[str, Any]:
        """Generate report template."""
        self.add_step("thought", f"Generating report for: {context.query}")
        
        prompt = f"""Create a report template based on this request:
REQUEST: {context.query}

Design a comprehensive report with:
1. Executive summary section
2. Key metrics section
3. Detailed data sections
4. SQL queries for each section

Return as JSON with sections array.
"""
        
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=prompt),
        ]
        
        response = self.chat(messages, LLMConfig(temperature=0.5))
        report = self.parse_json_response(response.content)
        
        self.add_step("action", "Generated report template")
        return report
    
    def _get_schema_summary(self, context: AgentContext) -> str:
        """Get a summary of the database schema."""
        lines = []
        for table_name, info in context.table_metadata.items():
            cols = info.get("columns", [])[:5]
            row_count = info.get("row_count", "?")
            lines.append(f"- {table_name}: {row_count} rows, columns: {', '.join(cols)}")
        return "\n".join(lines) if lines else "No schema information available"
    
    def _validate_widgets(self, widgets: List[Dict], context: AgentContext) -> List[Dict]:
        """Validate and clean widget configurations."""
        valid_types = ["bar", "line", "pie", "doughnut", "area", "stat_card", "table", "scatter"]
        validated = []
        
        for widget in widgets:
            if not isinstance(widget, dict):
                continue
            
            # Ensure required fields
            if "title" not in widget:
                widget["title"] = "Untitled Widget"
            
            if "type" not in widget or widget["type"] not in valid_types:
                widget["type"] = "bar"
            
            if "sql" not in widget:
                continue  # Skip widgets without SQL
            
            # Set defaults for dimensions
            widget.setdefault("w", 6)
            widget.setdefault("h", 4)
            
            validated.append(widget)
        
        return validated
    
    def suggest_visualizations(self, context: AgentContext, data: List[Dict]) -> List[Dict]:
        """Suggest appropriate visualizations for given data."""
        if not data:
            return []
        
        # Analyze data structure
        columns = list(data[0].keys()) if data else []
        numeric_cols = []
        categorical_cols = []
        date_cols = []
        
        for col in columns:
            sample_val = data[0].get(col)
            if isinstance(sample_val, (int, float)):
                numeric_cols.append(col)
            elif "date" in col.lower() or "time" in col.lower():
                date_cols.append(col)
            else:
                categorical_cols.append(col)
        
        suggestions = []
        
        # Time series suggestion
        if date_cols and numeric_cols:
            suggestions.append({
                "type": "line",
                "reason": "Time series data detected",
                "x_column": date_cols[0],
                "y_column": numeric_cols[0],
            })
        
        # Categorical comparison
        if categorical_cols and numeric_cols:
            suggestions.append({
                "type": "bar",
                "reason": "Categorical comparison possible",
                "x_column": categorical_cols[0],
                "y_column": numeric_cols[0],
            })
        
        # Distribution
        if len(numeric_cols) >= 2:
            suggestions.append({
                "type": "scatter",
                "reason": "Numeric correlation analysis",
                "x_column": numeric_cols[0],
                "y_column": numeric_cols[1],
            })
        
        return suggestions
