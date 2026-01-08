"""
AI-Powered Dashboard Generator.

Creates complete Power BI-like dashboards from a single natural language prompt.
Uses AI to:
- Analyze data schema
- Recommend visualizations
- Generate DAX measures
- Design dashboard layout
- Create widget configurations

Features:
- Single-prompt dashboard creation
- Smart visualization recommendations
- Automatic measure generation
- Responsive grid layouts
- Theme suggestions
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from django.conf import settings

from .cache_engine import InMemoryCacheEngine, get_cache_engine
from .measure_engine import MeasureEngine, DAXMeasure

logger = logging.getLogger(__name__)


@dataclass
class WidgetConfig:
    """Configuration for a dashboard widget."""
    id: str
    title: str
    type: str  # bar, line, pie, doughnut, area, stat_card, table
    table: str
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    aggregation: str = "sum"
    sql: Optional[str] = None
    measure: Optional[str] = None
    
    # Layout (12-column grid)
    x: int = 0
    y: int = 0
    w: int = 6
    h: int = 4
    
    # Formatting
    color: Optional[str] = None
    format_string: str = "#,##0.00"
    description: str = ""
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'title': self.title,
            'type': self.type,
            'table': self.table,
            'x_column': self.x_column,
            'y_column': self.y_column,
            'aggregation': self.aggregation,
            'sql': self.sql,
            'measure': self.measure,
            'x': self.x,
            'y': self.y,
            'w': self.w,
            'h': self.h,
            'color': self.color,
            'format_string': self.format_string,
            'description': self.description,
        }


@dataclass
class SlicerConfig:
    """Configuration for a dashboard slicer/filter."""
    id: str
    name: str
    column: str
    table: str
    type: str  # dropdown, multiselect, date_range, number_range
    values: List[Any] = field(default_factory=list)  # Available filter values
    selected: List[Any] = field(default_factory=list)  # Currently selected values
    is_required: bool = False
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'name': self.name,
            'column': self.column,
            'table': self.table,
            'type': self.type,
            'values': self.values,
            'selected': self.selected,
            'is_required': self.is_required,
        }


@dataclass
class DashboardConfig:
    """Complete dashboard configuration."""
    id: str
    name: str
    description: str
    datastore_id: str
    
    widgets: List[WidgetConfig] = field(default_factory=list)
    measures: List[DAXMeasure] = field(default_factory=list)
    slicers: List[SlicerConfig] = field(default_factory=list)  # Interactive filters
    filters: List[Dict] = field(default_factory=list)
    relationships: List[Dict] = field(default_factory=list)
    
    theme: str = "default"
    refresh_interval: int = 0  # 0 = manual refresh
    
    created_at: str = ""
    updated_at: str = ""
    version: str = "1.0"
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'datastore_id': self.datastore_id,
            'widgets': [w.to_dict() for w in self.widgets],
            'measures': [m.to_dict() for m in self.measures],
            'slicers': [s.to_dict() for s in self.slicers],
            'filters': self.filters,
            'relationships': self.relationships,
            'theme': self.theme,
            'refresh_interval': self.refresh_interval,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'version': self.version,
        }


class DashboardGenerator:
    """
    AI-powered dashboard generator.
    
    Creates complete Power BI-like dashboards from natural language prompts.
    
    Usage:
        generator = DashboardGenerator(datastore)
        
        # Generate from prompt
        dashboard = generator.generate(
            "Create a sales dashboard showing revenue trends, "
            "top customers, and regional performance"
        )
        
        # The dashboard includes:
        # - Recommended visualizations
        # - Auto-generated measures
        # - Optimal layout
        # - Widget configurations with SQL
    """
    
    # Chart type recommendations based on data patterns
    CHART_RECOMMENDATIONS = {
        'time_series': 'line',
        'comparison': 'bar',
        'distribution': 'pie',
        'correlation': 'scatter',
        'kpi': 'stat_card',
        'detail': 'table',
        'trend': 'area',
    }
    
    # Common prompts that trigger specific dashboard types
    DASHBOARD_TEMPLATES = {
        'sales': ['revenue', 'sales', 'orders', 'customers', 'products'],
        'analytics': ['analyze', 'trend', 'pattern', 'insight'],
        'operations': ['inventory', 'stock', 'operations', 'logistics'],
        'finance': ['profit', 'cost', 'expense', 'budget', 'financial'],
        'hr': ['employee', 'staff', 'department', 'salary'],
    }
    
    def __init__(
        self,
        datastore,
        cache_engine: InMemoryCacheEngine = None,
        measure_engine: MeasureEngine = None
    ):
        """
        Initialize dashboard generator.
        
        Args:
            datastore: DataStore model instance
            cache_engine: Optional cache engine
            measure_engine: Optional measure engine
        """
        self.datastore = datastore
        self.cache_engine = cache_engine or get_cache_engine()
        self.measure_engine = measure_engine or MeasureEngine(self.cache_engine)
        
        # Get schema information
        self.schema_info = self._get_schema_info()
    
    def _get_schema_info(self) -> Dict[str, Any]:
        """Get schema information from datastore."""
        tables = {}
        
        for table_profile in self.datastore.tables.all():
            raw_columns = table_profile.column_details or {}
            
            # Handle case where column_details is a list instead of dict
            if isinstance(raw_columns, list):
                # Convert list to dict (column_name: type or column_name: column_name)
                columns = {}
                for item in raw_columns:
                    if isinstance(item, dict):
                        # If it's a dict with name/type keys
                        name = item.get('name') or item.get('column_name') or str(item)
                        col_type = item.get('type') or item.get('data_type') or 'text'
                        columns[name] = col_type
                    elif isinstance(item, (list, tuple)) and len(item) >= 2:
                        columns[str(item[0])] = str(item[1])
                    else:
                        columns[str(item)] = 'text'
            else:
                columns = raw_columns
            
            # Categorize columns
            numeric_cols = []
            date_cols = []
            categorical_cols = []
            
            for col_name, col_type in columns.items():
                col_type_lower = str(col_type).lower()
                col_name_lower = col_name.lower()
                
                if any(t in col_type_lower for t in ['int', 'float', 'decimal', 'numeric', 'real', 'double']):
                    numeric_cols.append(col_name)
                elif any(t in col_type_lower for t in ['date', 'time', 'timestamp']):
                    date_cols.append(col_name)
                elif any(t in col_name_lower for t in ['date', 'time', 'created', 'updated', '_at']):
                    date_cols.append(col_name)
                else:
                    categorical_cols.append(col_name)
            
            tables[table_profile.table_name] = {
                'columns': columns,
                'row_count': table_profile.row_count,
                'numeric_columns': numeric_cols,
                'date_columns': date_cols,
                'categorical_columns': categorical_cols,
                'sample_rows': table_profile.sample_rows[:3] if table_profile.sample_rows else [],
            }
        
        return {'tables': tables}

    
    def generate(
        self, 
        prompt: str,
        widget_count: int = 6,
        use_ai: bool = True
    ) -> DashboardConfig:
        """
        Generate a complete dashboard from a natural language prompt.
        
        Args:
            prompt: Natural language description of desired dashboard
            widget_count: Target number of widgets (4-8 recommended)
            use_ai: Whether to use AI for generation (falls back to template if False)
        
        Returns:
            Complete DashboardConfig with widgets, measures, and layout
        """
        logger.info(f"Generating dashboard for prompt: {prompt[:100]}...")
        
        if use_ai:
            try:
                return self._generate_with_ai(prompt, widget_count)
            except Exception as e:
                logger.warning(f"AI generation failed, falling back to template: {e}")
        
        # Fallback to template-based generation
        return self._generate_from_template(prompt, widget_count)
    
    def _generate_with_ai(
        self, 
        prompt: str, 
        widget_count: int
    ) -> DashboardConfig:
        """Generate dashboard using AI."""
        # Build context for AI
        context = self._build_ai_context(prompt, widget_count)
        
        # Call LLM
        from ..llm_client import gemini_client
        
        ai_response = gemini_client.generate_dashboard_config({
            'tables': [
                {
                    'table_name': name,
                    'column_details': info['columns'],
                    'row_count': info['row_count'],
                    'sample_rows': info.get('sample_rows', [])[:2]
                }
                for name, info in self.schema_info['tables'].items()
            ],
            'user_query': prompt,
            'db_type': self.datastore.db_type or 'sqlite',
            'is_online': self.datastore.is_online_database,
            'widget_count': widget_count,
        })
        
        # Parse AI response
        config_data = ai_response.parsed if hasattr(ai_response, 'parsed') else ai_response
        
        # Convert to DashboardConfig
        return self._parse_ai_response(config_data, prompt)
    
    def _build_ai_context(self, prompt: str, widget_count: int) -> str:
        """Build context string for AI."""
        tables_info = []
        
        for table_name, info in self.schema_info['tables'].items():
            cols = list(info['columns'].keys())[:10]  # Limit columns
            tables_info.append(
                f"- {table_name} ({info['row_count']} rows): {', '.join(cols)}"
            )
        
        return f"""
Database: {self.datastore.name}
Type: {self.datastore.db_type or 'sqlite'}

Tables:
{chr(10).join(tables_info)}

User Request: {prompt}
Target Widgets: {widget_count}

Generate a dashboard with:
1. KPI cards for key metrics
2. Charts showing trends and comparisons
3. Tables for detailed views
"""
    
    def _parse_ai_response(
        self, 
        response: Dict[str, Any],
        original_prompt: str
    ) -> DashboardConfig:
        """Parse AI response into DashboardConfig."""
        dashboard_id = str(uuid4())
        now = datetime.now().isoformat()
        
        # Extract widgets
        widgets = []
        raw_widgets = response.get('widgets', [])
        
        for i, w in enumerate(raw_widgets):
            widget = WidgetConfig(
                id=f"widget_{i}_{uuid4().hex[:8]}",
                title=w.get('title', f'Widget {i+1}'),
                type=w.get('type', 'bar'),
                table=w.get('table', ''),
                x_column=w.get('x_column'),
                y_column=w.get('y_column'),
                aggregation=w.get('aggregation', w.get('agg', 'sum')),
                sql=w.get('sql'),
                w=w.get('w', 6),
                h=w.get('h', 4),
                x=w.get('x', (i % 2) * 6),
                y=w.get('y', (i // 2) * 4),
                description=w.get('description', ''),
            )
            widgets.append(widget)
        
        # Auto-layout if positions not set properly
        widgets = self._auto_layout(widgets)
        
        # Generate measures based on widgets
        measures = self._generate_measures_from_widgets(widgets)
        
        return DashboardConfig(
            id=dashboard_id,
            name=response.get('title', self._generate_title(original_prompt)),
            description=response.get('description', original_prompt),
            datastore_id=str(self.datastore.id),
            widgets=widgets,
            measures=measures,
            filters=response.get('filters', []),
            theme=response.get('theme', 'default'),
            created_at=now,
            updated_at=now,
        )
    
    def _generate_from_template(
        self, 
        prompt: str, 
        widget_count: int
    ) -> DashboardConfig:
        """Generate dashboard using template-based logic."""
        dashboard_id = str(uuid4())
        now = datetime.now().isoformat()
        
        # Detect dashboard type from prompt
        dashboard_type = self._detect_dashboard_type(prompt)
        
        # Parse user-requested chart types
        requested_chart_types = self._parse_requested_chart_types(prompt)
        
        # Find relevant tables
        relevant_tables = self._find_relevant_tables(prompt)
        
        if not relevant_tables:
            relevant_tables = list(self.schema_info['tables'].keys())[:3]
        
        # Generate widgets (with user-requested chart types if specified)
        widgets = self._generate_template_widgets(
            relevant_tables, 
            widget_count,
            dashboard_type,
            requested_chart_types  # Pass user requests
        )
        
        # Auto-layout widgets
        widgets = self._auto_layout(widgets)
        
        # Generate slicers for interactive filtering
        slicers = self._generate_slicers(relevant_tables)
        
        # Generate measures
        measures = self._generate_measures_from_widgets(widgets)
        
        return DashboardConfig(
            id=dashboard_id,
            name=self._generate_title(prompt),
            description=prompt,
            datastore_id=str(self.datastore.id),
            widgets=widgets,
            measures=measures,
            slicers=slicers,
            theme='default',
            created_at=now,
            updated_at=now,
        )
    
    def _detect_dashboard_type(self, prompt: str) -> str:
        """Detect dashboard type from prompt keywords."""
        prompt_lower = prompt.lower()
        
        for dashboard_type, keywords in self.DASHBOARD_TEMPLATES.items():
            if any(kw in prompt_lower for kw in keywords):
                return dashboard_type
        
        return 'analytics'  # Default
    
    def _find_relevant_tables(self, prompt: str) -> List[str]:
        """Find tables that are relevant to the prompt."""
        prompt_lower = prompt.lower()
        relevant = []
        
        for table_name in self.schema_info['tables'].keys():
            # Check if table name is mentioned
            if table_name.lower() in prompt_lower:
                relevant.append(table_name)
                continue
            
            # Check if any column names match
            info = self.schema_info['tables'][table_name]
            for col in info['columns'].keys():
                if col.lower() in prompt_lower:
                    relevant.append(table_name)
                    break
        
        return relevant
    
    def _parse_requested_chart_types(self, prompt: str) -> List[str]:
        """
        Parse the user's prompt to extract explicitly requested chart types.
        Returns a list of chart types that the user wants.
        """
        prompt_lower = prompt.lower()
        requested_types = []
        
        # Chart type mappings with common variations
        chart_keywords = {
            'bar': ['bar chart', 'bar graph', 'column chart', 'bar visualization'],
            'line': ['line chart', 'line graph', 'trend line', 'time series'],
            'area': ['area chart', 'area graph', 'filled line'],
            'pie': ['pie chart', 'pie graph'],
            'doughnut': ['doughnut chart', 'donut chart', 'ring chart'],
            'scatter': ['scatter plot', 'scatter chart', 'scatter graph', 'correlation plot'],
            'radar': ['radar chart', 'spider chart', 'web chart'],
            'polarArea': ['polar area', 'polar chart', 'radial chart']
        }
        
        for chart_type, keywords in chart_keywords.items():
            if any(keyword in prompt_lower for keyword in keywords):
                requested_types.append(chart_type)
        
        return requested_types
    
    def _generate_template_widgets(
        self,
        tables: List[str],
        widget_count: int,
        dashboard_type: str,
        requested_chart_types: List[str] = None
    ) -> List[WidgetConfig]:
        """Generate widgets using template logic, honoring user-requested chart types."""
        widgets = []
        widget_num = 0
        
        # If user explicitly requested specific chart types, generate those
        if requested_chart_types and len(requested_chart_types) > 0:
            for table_name in tables:
                if widget_num >= widget_count:
                    break
                
                info = self.schema_info['tables'].get(table_name, {})
                numeric_cols = info.get('numeric_columns', [])
                date_cols = info.get('date_columns', [])        
                cat_cols = info.get('categorical_columns', [])
                
                # First, always add KPI cards for key metrics (if we have room)
                kpi_count = min(3, widget_count - len(requested_chart_types), len(numeric_cols))
                for i in range(kpi_count):
                    if widget_num >= widget_count or i >= len(numeric_cols):
                        break
                    
                    widgets.append(WidgetConfig(
                        id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                        title=f"Total {numeric_cols[i].replace('_', ' ').title()}",
                        type='stat_card',
                        table=table_name,
                        y_column=numeric_cols[i],
                        aggregation='sum',
                        sql=f"SELECT SUM({numeric_cols[i]}) as value FROM {table_name}",
                        w=3,
                        h=2,
                    ))
                    widget_num += 1
                
                # Generate each requested chart type
                for chart_type in requested_chart_types:
                    if widget_num >= widget_count:
                        break
                    
                    # Generate appropriate widget based on requested type
                    # WITH DATA VALIDATION - only create if data supports it
                    widget = None
                    
                    if chart_type == 'bar':
                        if cat_cols and numeric_cols:  # Requires categories AND numbers
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"{numeric_cols[0].replace('_', ' ').title()} by {cat_cols[0].replace('_', ' ').title()}",
                                type='bar',
                                table=table_name,
                                x_column=cat_cols[0],
                                y_column=numeric_cols[0],
                                aggregation='sum',
                                sql=f"SELECT {cat_cols[0]}, SUM({numeric_cols[0]}) as value FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY value DESC LIMIT 10",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires categorical and numeric columns")
                    
                    elif chart_type == 'line':
                        if date_cols and numeric_cols:  # Requires dates AND numbers
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"{numeric_cols[0].replace('_', ' ').title()} Over Time",
                                type='line',
                                table=table_name,
                                x_column=date_cols[0],
                                y_column=numeric_cols[0],
                                aggregation='sum',
                                sql=f"SELECT {date_cols[0]}, SUM({numeric_cols[0]}) as value FROM {table_name} GROUP BY {date_cols[0]} ORDER BY {date_cols[0]} LIMIT 30",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires date and numeric columns")
                    
                    elif chart_type == 'area':
                        if date_cols and numeric_cols:  # Requires dates AND numbers
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"{numeric_cols[0].replace('_', ' ').title()} Trend Analysis",
                                type='area',
                                table=table_name,
                                x_column=date_cols[0],
                                y_column=numeric_cols[0],
                                aggregation='sum',
                                sql=f"SELECT {date_cols[0]}, SUM({numeric_cols[0]}) as value FROM {table_name} GROUP BY {date_cols[0]} ORDER BY {date_cols[0]} LIMIT 30",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires date and numeric columns")
                    
                    elif chart_type == 'pie':
                        if cat_cols:  # Only requires categories
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"{cat_cols[0].replace('_', ' ').title()} Distribution",
                                type='pie',
                                table=table_name,
                                x_column=cat_cols[0],
                                y_column=cat_cols[0],
                                aggregation='count',
                                sql=f"SELECT {cat_cols[0]}, COUNT(*) as count FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY count DESC LIMIT 8",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires categorical columns")
                    
                    elif chart_type == 'doughnut':
                        if cat_cols:  # Only requires categories
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"{cat_cols[0].replace('_', ' ').title()} Distribution",
                                type='doughnut',
                                table=table_name,
                                x_column=cat_cols[0],
                                y_column=cat_cols[0],
                                aggregation='count',
                                sql=f"SELECT {cat_cols[0]}, COUNT(*) as count FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY count DESC LIMIT 8",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires categorical columns")
                    
                    elif chart_type == 'scatter':
                        if len(numeric_cols) >= 2:  # Requires at least 2 numeric columns
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"{numeric_cols[0].replace('_', ' ').title()} vs {numeric_cols[1].replace('_', ' ').title()}",
                                type='scatter',
                                table=table_name,
                                x_column=numeric_cols[0],
                                y_column=numeric_cols[1],
                                aggregation='none',
                                sql=f"SELECT {numeric_cols[0]}, {numeric_cols[1]} FROM {table_name} WHERE {numeric_cols[0]} IS NOT NULL AND {numeric_cols[1]} IS NOT NULL LIMIT 100",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires at least 2 numeric columns")
                    
                    elif chart_type == 'radar':
                        if cat_cols and len(numeric_cols) >= 3:  # Requires categories AND 3+ numeric columns
                            metrics = ', '.join([f"AVG({col}) as avg_{col}" for col in numeric_cols[:3]])
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"Multi-Dimensional Analysis",
                                type='radar',
                                table=table_name,
                                x_column=cat_cols[0],
                                y_column=numeric_cols[0],
                                aggregation='avg',
                                sql=f"SELECT {cat_cols[0]}, {metrics} FROM {table_name} GROUP BY {cat_cols[0]} LIMIT 6",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires categorical column and at least 3 numeric columns")
                    
                    elif chart_type == 'polarArea':
                        if cat_cols:  # Only requires categories
                            widget = WidgetConfig(
                                id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                                title=f"Radial {cat_cols[0].replace('_', ' ').title()} View",
                                type='polarArea',
                                table=table_name,
                                x_column=cat_cols[0],
                                y_column=numeric_cols[0] if numeric_cols else cat_cols[0],
                                aggregation='sum' if numeric_cols else 'count',
                                sql=f"SELECT {cat_cols[0]}, {'SUM(' + numeric_cols[0] + ')' if numeric_cols else 'COUNT(*)'} as value FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY value DESC LIMIT 8",
                                w=6,
                                h=4,
                            )
                        else:
                            logger.warning(f"Skipping {chart_type} chart - requires categorical columns")
                    
                    if widget:
                        widgets.append(widget)
                        widget_num += 1
                    else:
                        logger.info(f"Chart type '{chart_type}' not created - data doesn't support it")
            
            return widgets

        
        # Otherwise, use automatic template logic
        for table_name in tables:
            if widget_num >= widget_count:
                break
            
            info = self.schema_info['tables'].get(table_name, {})
            numeric_cols = info.get('numeric_columns', [])
            date_cols = info.get('date_columns', [])
            cat_cols = info.get('categorical_columns', [])
            
            # 1. Add KPI card for first numeric column
            if numeric_cols and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"Total {numeric_cols[0].replace('_', ' ').title()}",
                    type='stat_card',
                    table=table_name,
                    y_column=numeric_cols[0],
                    aggregation='sum',
                    sql=f"SELECT SUM({numeric_cols[0]}) as value FROM {table_name}",
                    w=3,
                    h=2,
                ))
                widget_num += 1
            
            # 2. Add AREA chart for trends (Power BI style)
            if date_cols and numeric_cols and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"{numeric_cols[0].replace('_', ' ').title()} Trend Analysis",
                    type='area',
                    table=table_name,
                    x_column=date_cols[0],
                    y_column=numeric_cols[0],
                    aggregation='sum',
                    sql=f"SELECT {date_cols[0]}, SUM({numeric_cols[0]}) as value FROM {table_name} GROUP BY {date_cols[0]} ORDER BY {date_cols[0]} LIMIT 30",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 3. Add LINE chart for time series comparison
            if date_cols and len(numeric_cols) >= 2 and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"Multi-Metric Timeline",
                    type='line',
                    table=table_name,
                    x_column=date_cols[0],
                    y_column=numeric_cols[1] if len(numeric_cols) > 1 else numeric_cols[0],
                    aggregation='avg',
                    sql=f"SELECT {date_cols[0]}, AVG({numeric_cols[1] if len(numeric_cols) > 1 else numeric_cols[0]}) as value FROM {table_name} GROUP BY {date_cols[0]} ORDER BY {date_cols[0]} LIMIT 30",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 4. Add BAR chart for category comparison
            if cat_cols and numeric_cols and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"Top {cat_cols[0].replace('_', ' ').title()} Performance",
                    type='bar',
                    table=table_name,
                    x_column=cat_cols[0],
                    y_column=numeric_cols[0],
                    aggregation='sum',
                    sql=f"SELECT {cat_cols[0]}, SUM({numeric_cols[0]}) as value FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY value DESC LIMIT 10",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 5. Add DOUGHNUT chart for distribution
            if len(cat_cols) > 0 and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"{cat_cols[0].replace('_', ' ').title()} Distribution",
                    type='doughnut',
                    table=table_name,
                    x_column=cat_cols[0],
                    y_column=cat_cols[0],
                    aggregation='count',
                    sql=f"SELECT {cat_cols[0]}, COUNT(*) as count FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY count DESC LIMIT 8",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 6. Add RADAR chart for multi-dimensional comparison (Power BI style)
            if len(cat_cols) > 0 and len(numeric_cols) >= 3 and widget_num < widget_count:
                # Select top categories with multiple metrics
                metrics = ', '.join([f"AVG({col}) as avg_{col}" for col in numeric_cols[:3]])
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"Multi-Dimensional Analysis",
                    type='radar',
                    table=table_name,
                    x_column=cat_cols[0],
                    y_column=numeric_cols[0],
                    aggregation='avg',
                    sql=f"SELECT {cat_cols[0]}, {metrics} FROM {table_name} GROUP BY {cat_cols[0]} LIMIT 6",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 7. Add SCATTER chart for correlation analysis (Power BI style)
            if len(numeric_cols) >= 2 and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"{numeric_cols[0].replace('_', ' ').title()} vs {numeric_cols[1].replace('_', ' ').title()}",
                    type='scatter',
                    table=table_name,
                    x_column=numeric_cols[0],
                    y_column=numeric_cols[1],
                    aggregation='none',
                    sql=f"SELECT {numeric_cols[0]}, {numeric_cols[1]} FROM {table_name} WHERE {numeric_cols[0]} IS NOT NULL AND {numeric_cols[1]} IS NOT NULL LIMIT 100",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 8. Add POLAR AREA chart for radial comparison (Power BI style)
            if len(cat_cols) > 0 and widget_num < widget_count:
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"Radial {cat_cols[0].replace('_', ' ').title()} View",
                    type='polarArea',
                    table=table_name,
                    x_column=cat_cols[0],
                    y_column=numeric_cols[0] if numeric_cols else cat_cols[0],
                    aggregation='sum' if numeric_cols else 'count',
                    sql=f"SELECT {cat_cols[0]}, {'SUM(' + numeric_cols[0] + ')' if numeric_cols else 'COUNT(*)'} as value FROM {table_name} GROUP BY {cat_cols[0]} ORDER BY value DESC LIMIT 8",
                    w=6,
                    h=4,
                ))
                widget_num += 1
            
            # 9. Add data table
            if widget_num < widget_count:
                cols = list(info.get('columns', {}).keys())[:6]
                widgets.append(WidgetConfig(
                    id=f"widget_{widget_num}_{uuid4().hex[:8]}",
                    title=f"{table_name.replace('_', ' ').title()} Details",
                    type='table',
                    table=table_name,
                    sql=f"SELECT {', '.join(cols)} FROM {table_name} ORDER BY 1 DESC LIMIT 20",
                    w=12,
                    h=4,
                ))
                widget_num += 1
        
        return widgets
    
    def _auto_layout(self, widgets: List[WidgetConfig]) -> List[WidgetConfig]:
        """
        Auto-layout widgets in a responsive 12-column grid.
        
        Layout strategy:
        - KPI cards: 3 columns each, 4 per row
        - Charts: 6 columns each, 2 per row
        - Tables: 12 columns, full width
        """
        current_x = 0
        current_y = 0
        row_height = 0
        
        for widget in widgets:
            # Adjust width based on type
            if widget.type == 'stat_card':
                widget.w = 3
                widget.h = 2
            elif widget.type == 'table':
                widget.w = 12
                widget.h = 4
            else:
                widget.w = min(widget.w, 6)
                widget.h = max(widget.h, 4)
            
            # Check if widget fits in current row
            if current_x + widget.w > 12:
                # Move to next row
                current_x = 0
                current_y += row_height
                row_height = 0
            
            widget.x = current_x
            widget.y = current_y
            
            current_x += widget.w
            row_height = max(row_height, widget.h)
        
        return widgets
    
    def _generate_measures_from_widgets(
        self, 
        widgets: List[WidgetConfig]
    ) -> List[DAXMeasure]:
        """Generate DAX measures from widget configurations."""
        measures = []
        seen_measures = set()
        
        for widget in widgets:
            if widget.type == 'stat_card' and widget.y_column and widget.table:
                measure_name = f"Total {widget.y_column.replace('_', ' ').title()}"
                
                if measure_name not in seen_measures:
                    measure = DAXMeasure(
                        name=measure_name,
                        expression=f"SUM({widget.table}[{widget.y_column}])",
                        format_string="#,##0.00",
                        description=f"Sum of {widget.y_column} from {widget.table}",
                        table=widget.table
                    )
                    measures.append(measure)
                    seen_measures.add(measure_name)
                    
                    # Also define in the measure engine
                    self.measure_engine.define_measure(
                        measure_name,
                        measure.expression,
                        measure.format_string,
                        measure.description
                    )
        
        return measures
    
    def _generate_slicers(self, tables: List[str]) -> List[SlicerConfig]:
        """Generate interactive slicers for categorical and date columns."""
        slicers = []
        slicer_id = 0
        
        for table_name in tables:
            if slicer_id >= 5:  # Limit to 5 slicers max
                break
            
            info = self.schema_info['tables'].get(table_name, {})
            cat_cols = info.get('categorical_columns', [])
            date_cols = info.get('date_columns', [])
            
            # Add categorical slicers (multiselect)
            for col in cat_cols[:2]:  # Max 2 per table
                if slicer_id >= 5:
                    break
                
                try:
                    # Fetch distinct values
                    if self.datastore.is_online_database:
                        from ...db_connection import execute_online_query
                        result = execute_online_query(
                            self.datastore,
                            f"SELECT DISTINCT {col} FROM {table_name} WHERE {col} IS NOT NULL ORDER BY {col} LIMIT 50"
                        )
                        distinct_values = [row[0] for row in result.get('rows', [])]
                    else:
                        # Local SQLite
                        import sqlite3
                        conn = sqlite3.connect(self.datastore.db_file.path)
                        cursor = conn.cursor()
                        cursor.execute(f"SELECT DISTINCT {col} FROM {table_name} WHERE {col} IS NOT NULL ORDER BY {col} LIMIT 50")
                        distinct_values = [row[0] for row in cursor.fetchall()]
                        conn.close()
                    
                    slicers.append(SlicerConfig(
                        id=f"slicer_{slicer_id}",
                        name=col.replace('_', ' ').title(),
                        column=col,
                        table=table_name,
                        type='multiselect',
                        values=distinct_values,
                        selected=[]
                    ))
                    slicer_id += 1
                    
                except Exception as e:
                    logger.warning(f"Could not create slicer for {table_name}.{col}: {e}")
            
            # Add date range slicers
            for col in date_cols[:1]:  # Max 1 date per table
                if slicer_id >= 5:
                    break
                
                try:
                    slicers.append(SlicerConfig(
                        id=f"slicer_{slicer_id}",
                        name=col.replace('_', ' ').title(),
                        column=col,
                        table=table_name,
                        type='date_range',
                        values=[],  # Will be populated by frontend
                        selected=[]
                    ))
                    slicer_id += 1
                    
                except Exception as e:
                    logger.warning(f"Could not create date slicer for {table_name}.{col}: {e}")
        
        return slicers
    
    def _generate_title(self, prompt: str) -> str:
        """Generate a dashboard title from the prompt."""
        # Extract key words
        words = prompt.replace(',', '').replace('.', '').split()
        
        # Remove common words
        stop_words = {'a', 'an', 'the', 'and', 'or', 'for', 'to', 'of', 'in', 'on', 'by', 
                      'with', 'create', 'show', 'display', 'make', 'generate', 'build'}
        
        key_words = [w.title() for w in words if w.lower() not in stop_words][:4]
        
        if key_words:
            return ' '.join(key_words) + ' Dashboard'
        
        return f"{self.datastore.name} Dashboard"
    
    def suggest_visualizations(
        self, 
        table_name: str
    ) -> List[Dict[str, Any]]:
        """
        Suggest appropriate visualizations for a table.
        
        Args:
            table_name: Name of the table to analyze
        
        Returns:
            List of visualization suggestions with rationale
        """
        info = self.schema_info['tables'].get(table_name, {})
        suggestions = []
        
        numeric_cols = info.get('numeric_columns', [])
        date_cols = info.get('date_columns', [])
        cat_cols = info.get('categorical_columns', [])
        
        # Time series
        if date_cols and numeric_cols:
            suggestions.append({
                'type': 'line',
                'title': f'{numeric_cols[0]} Over Time',
                'x_column': date_cols[0],
                'y_column': numeric_cols[0],
                'reason': 'Time series data detected - line chart shows trends effectively'
            })
        
        # Categorical comparison
        if cat_cols and numeric_cols:
            suggestions.append({
                'type': 'bar',
                'title': f'{numeric_cols[0]} by {cat_cols[0]}',
                'x_column': cat_cols[0],
                'y_column': numeric_cols[0],
                'reason': 'Categorical + numeric data - bar chart enables comparison'
            })
        
        # Distribution
        if cat_cols:
            suggestions.append({
                'type': 'pie',
                'title': f'Distribution by {cat_cols[0]}',
                'x_column': cat_cols[0],
                'y_column': None,
                'aggregation': 'count',
                'reason': 'Low cardinality categorical - pie chart shows proportions'
            })
        
        # Numeric correlation
        if len(numeric_cols) >= 2:
            suggestions.append({
                'type': 'scatter',
                'title': f'{numeric_cols[0]} vs {numeric_cols[1]}',
                'x_column': numeric_cols[0],
                'y_column': numeric_cols[1],
                'reason': 'Multiple numeric columns - scatter plot shows correlation'
            })
        
        # KPIs for each numeric column
        for col in numeric_cols[:3]:
            suggestions.append({
                'type': 'stat_card',
                'title': f'Total {col.replace("_", " ").title()}',
                'y_column': col,
                'aggregation': 'sum',
                'reason': f'Key metric: {col}'
            })
        
        return suggestions
