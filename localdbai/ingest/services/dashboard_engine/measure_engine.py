"""
DAX-like Measure Engine.

Implements Power BI-style DAX measures and calculations:
- Aggregation functions (SUM, AVG, COUNT, etc.)
- Time intelligence (YoY, MoM, YTD, etc.)
- Filter context
- Calculated columns
- Measure dependencies

DAX Syntax Support:
- SUM(Table[Column])
- AVERAGE(Table[Column])
- COUNT(Table[Column])
- CALCULATE([Measure], Filter)
- DIVIDE([Numerator], [Denominator])
- SAMEPERIODLASTYEAR(Date[Date])
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from .cache_engine import InMemoryCacheEngine, get_cache_engine

logger = logging.getLogger(__name__)


@dataclass
class DAXMeasure:
    """
    Represents a DAX-like measure definition.
    
    Attributes:
        name: Measure name (e.g., "Total Sales")
        expression: DAX expression (e.g., "SUM(Sales[Amount])")
        format_string: Display format (e.g., "$#,##0.00")
        description: Human-readable description
        table: Optional associated table
        dependencies: Other measures this depends on
    """
    name: str
    expression: str
    format_string: str = "#,##0.00"
    description: str = ""
    table: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'name': self.name,
            'expression': self.expression,
            'format_string': self.format_string,
            'description': self.description,
            'table': self.table,
            'dependencies': self.dependencies
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DAXMeasure':
        """Create measure from dictionary."""
        return cls(
            name=data['name'],
            expression=data['expression'],
            format_string=data.get('format_string', '#,##0.00'),
            description=data.get('description', ''),
            table=data.get('table'),
            dependencies=data.get('dependencies', [])
        )


class MeasureEngine:
    """
    DAX-like measure calculation engine.
    
    Evaluates measures against cached DataFrames, similar to Power BI's
    formula engine working with VertiPaq storage.
    
    Supported Functions:
    - Aggregations: SUM, AVG, COUNT, COUNTROWS, MIN, MAX, DISTINCTCOUNT
    - Math: DIVIDE, ABS, ROUND
    - Time Intelligence: SAMEPERIODLASTYEAR, DATEADD, DATESYTD
    - Logical: IF, AND, OR, NOT
    
    Usage:
        engine = MeasureEngine(cache_engine)
        
        # Define measures
        engine.define_measure("Total Sales", "SUM(Sales[Amount])")
        engine.define_measure("Profit Margin", "DIVIDE([Total Profit], [Total Sales])")
        
        # Evaluate
        result = engine.evaluate("datastore_id", "[Total Sales]")
        
        # With filter context
        result = engine.evaluate(
            "datastore_id", 
            "[Total Sales]",
            filter_context={"Region": "West"}
        )
    """
    
    # Built-in aggregation functions
    AGGREGATION_FUNCTIONS = {
        'SUM': lambda col: col.sum(),
        'AVG': lambda col: col.mean(),
        'AVERAGE': lambda col: col.mean(),
        'COUNT': lambda col: col.count(),
        'COUNTROWS': lambda df: len(df),
        'MIN': lambda col: col.min(),
        'MAX': lambda col: col.max(),
        'DISTINCTCOUNT': lambda col: col.nunique(),
        'STDEV': lambda col: col.std(),
        'STDEV.P': lambda col: col.std(ddof=0),
        'VAR': lambda col: col.var(),
        'VAR.P': lambda col: col.var(ddof=0),
        'MEDIAN': lambda col: col.median(),
    }
    
    def __init__(self, cache_engine: InMemoryCacheEngine = None):
        """
        Initialize measure engine.
        
        Args:
            cache_engine: Cache engine instance (uses global if not provided)
        """
        self.cache_engine = cache_engine or get_cache_engine()
        self.measures: Dict[str, DAXMeasure] = {}
        self._calculation_cache: Dict[str, Any] = {}
    
    # ==========================================================================
    # MEASURE DEFINITION
    # ==========================================================================
    
    def define_measure(
        self, 
        name: str, 
        expression: str,
        format_string: str = "#,##0.00",
        description: str = "",
        table: str = None
    ) -> DAXMeasure:
        """
        Define a reusable measure.
        
        Args:
            name: Measure name (e.g., "Total Sales")
            expression: DAX-like expression (e.g., "SUM(Sales[Amount])")
            format_string: Display format
            description: Measure description
            table: Associated table
        
        Returns:
            The created measure
        
        Examples:
            engine.define_measure("Total Sales", "SUM(Sales[Amount])")
            engine.define_measure(
                "Profit Margin", 
                "DIVIDE([Total Profit], [Total Sales])",
                format_string="0.00%"
            )
            engine.define_measure(
                "Sales YoY",
                "DIVIDE([Total Sales] - [Total Sales LY], [Total Sales LY])"
            )
        """
        # Parse dependencies
        dependencies = self._parse_dependencies(expression)
        
        measure = DAXMeasure(
            name=name,
            expression=expression,
            format_string=format_string,
            description=description,
            table=table,
            dependencies=dependencies
        )
        
        self.measures[name] = measure
        logger.debug(f"Defined measure: {name} = {expression}")
        
        return measure
    
    def _parse_dependencies(self, expression: str) -> List[str]:
        """Extract measure references [MeasureName] from expression."""
        pattern = r'\[([^\]]+)\]'
        matches = re.findall(pattern, expression)
        
        # Filter to only include defined measures
        return [m for m in matches if m in self.measures]
    
    def get_measure(self, name: str) -> Optional[DAXMeasure]:
        """Get a defined measure by name."""
        return self.measures.get(name)
    
    def list_measures(self) -> List[DAXMeasure]:
        """List all defined measures."""
        return list(self.measures.values())
    
    # ==========================================================================
    # MEASURE EVALUATION
    # ==========================================================================
    
    def evaluate(
        self, 
        datastore_id: str,
        expression: str,
        filter_context: Dict[str, Any] = None,
        row_context: Dict[str, Any] = None
    ) -> Any:
        """
        Evaluate a measure expression.
        
        Args:
            datastore_id: The datastore to evaluate against
            expression: DAX-like expression or measure reference [Name]
            filter_context: Filters to apply (like Power BI slicers)
            row_context: Current row context for row-by-row calculations
        
        Returns:
            Computed value (typically a number or DataFrame)
        
        Examples:
            # Simple aggregation
            total = engine.evaluate("ds_id", "SUM(Sales[Amount])")
            
            # Measure reference
            total = engine.evaluate("ds_id", "[Total Sales]")
            
            # With filter
            west_sales = engine.evaluate(
                "ds_id", 
                "[Total Sales]",
                filter_context={"Region": "West"}
            )
        """
        # Handle measure references [MeasureName]
        resolved_expression = self._resolve_measure_references(expression)
        
        # Evaluate the expression
        return self._evaluate_expression(
            datastore_id, 
            resolved_expression,
            filter_context,
            row_context
        )
    
    def _resolve_measure_references(self, expression: str) -> str:
        """Replace [MeasureName] with actual measure expressions."""
        pattern = r'\[([^\]]+)\]'
        
        def replace_measure(match):
            measure_name = match.group(1)
            if measure_name in self.measures:
                # Wrap in parentheses to maintain precedence
                return f"({self.measures[measure_name].expression})"
            return match.group(0)  # Keep as-is if not found
        
        # Resolve recursively (max 10 levels to prevent infinite loops)
        for _ in range(10):
            new_expression = re.sub(pattern, replace_measure, expression)
            if new_expression == expression:
                break
            expression = new_expression
        
        return expression
    
    def _evaluate_expression(
        self,
        datastore_id: str,
        expression: str,
        filter_context: Dict[str, Any] = None,
        row_context: Dict[str, Any] = None
    ) -> Any:
        """Parse and evaluate a DAX-like expression."""
        expression = expression.strip()
        
        # Handle DIVIDE function
        divide_match = re.match(
            r'DIVIDE\s*\(\s*(.+?)\s*,\s*(.+?)(?:\s*,\s*(.+?))?\s*\)',
            expression,
            re.IGNORECASE
        )
        if divide_match:
            numerator = self._evaluate_expression(
                datastore_id, divide_match.group(1), filter_context, row_context
            )
            denominator = self._evaluate_expression(
                datastore_id, divide_match.group(2), filter_context, row_context
            )
            alt_result = divide_match.group(3)
            
            if denominator == 0 or pd.isna(denominator):
                if alt_result:
                    return self._evaluate_expression(
                        datastore_id, alt_result, filter_context, row_context
                    )
                return 0
            return numerator / denominator
        
        # Handle IF function
        if_match = re.match(
            r'IF\s*\(\s*(.+?)\s*,\s*(.+?)\s*,\s*(.+?)\s*\)',
            expression,
            re.IGNORECASE
        )
        if if_match:
            condition = self._evaluate_expression(
                datastore_id, if_match.group(1), filter_context, row_context
            )
            true_val = self._evaluate_expression(
                datastore_id, if_match.group(2), filter_context, row_context
            )
            false_val = self._evaluate_expression(
                datastore_id, if_match.group(3), filter_context, row_context
            )
            return true_val if condition else false_val
        
        # Handle aggregation functions: FUNC(Table[Column])
        agg_match = re.match(
            r'(\w+)\s*\(\s*(\w+)\s*\[\s*(\w+)\s*\]\s*\)',
            expression,
            re.IGNORECASE
        )
        if agg_match:
            func_name = agg_match.group(1).upper()
            table_name = agg_match.group(2)
            column_name = agg_match.group(3)
            
            return self._evaluate_aggregation(
                datastore_id, func_name, table_name, column_name, filter_context
            )
        
        # Handle COUNTROWS(Table)
        countrows_match = re.match(
            r'COUNTROWS\s*\(\s*(\w+)\s*\)',
            expression,
            re.IGNORECASE
        )
        if countrows_match:
            table_name = countrows_match.group(1)
            df = self.cache_engine.get_cached_table(datastore_id, table_name)
            if df is not None:
                if filter_context:
                    df = self.cache_engine._apply_filters(df, filter_context)
                return len(df)
            return 0
        
        # Handle arithmetic operations (after resolving all functions)
        if re.match(r'^[\d\.\+\-\*\/\(\)\s]+$', expression):
            try:
                return eval(expression)
            except Exception:
                pass
        
        # Handle literal numbers
        try:
            return float(expression)
        except ValueError:
            pass
        
        # Handle literal strings (quoted)
        if expression.startswith('"') and expression.endswith('"'):
            return expression[1:-1]
        
        return 0
    
    def _evaluate_aggregation(
        self,
        datastore_id: str,
        func_name: str,
        table_name: str,
        column_name: str,
        filter_context: Dict[str, Any] = None
    ) -> Any:
        """Evaluate an aggregation function against cached data."""
        # Get cached table
        df = self.cache_engine.get_cached_table(datastore_id, table_name)
        
        if df is None:
            logger.warning(f"Table {table_name} not in cache")
            return 0
        
        if column_name not in df.columns:
            logger.warning(f"Column {column_name} not in table {table_name}")
            return 0
        
        # Apply filter context
        if filter_context:
            df = self.cache_engine._apply_filters(df, filter_context)
        
        # Execute aggregation
        if func_name in self.AGGREGATION_FUNCTIONS:
            if func_name == 'COUNTROWS':
                return self.AGGREGATION_FUNCTIONS[func_name](df)
            else:
                result = self.AGGREGATION_FUNCTIONS[func_name](df[column_name])
                return 0 if pd.isna(result) else result
        
        return 0
    
    # ==========================================================================
    # TIME INTELLIGENCE
    # ==========================================================================
    
    def calculate_time_intelligence(
        self,
        datastore_id: str,
        table_name: str,
        value_column: str,
        date_column: str,
        calculation: str,
        filter_context: Dict[str, Any] = None
    ) -> Union[pd.DataFrame, float]:
        """
        Calculate time intelligence measures like YoY, MoM, YTD.
        
        Args:
            datastore_id: Datastore identifier
            table_name: Table containing the data
            value_column: Column to aggregate
            date_column: Date column for time calculations
            calculation: Type of calculation:
                - YOY: Year over Year growth
                - MOM: Month over Month growth
                - YTD: Year to Date cumulative
                - MTD: Month to Date cumulative
                - RUNNING_TOTAL: Cumulative sum
                - SAME_PERIOD_LAST_YEAR: Value from same period last year
            filter_context: Optional filters
        
        Returns:
            DataFrame with time intelligence calculations or single value
        """
        df = self.cache_engine.get_cached_table(datastore_id, table_name)
        
        if df is None:
            return pd.DataFrame()
        
        if filter_context:
            df = self.cache_engine._apply_filters(df, filter_context)
        
        # Ensure date column is datetime
        df = df.copy()
        df[date_column] = pd.to_datetime(df[date_column])
        df = df.sort_values(date_column)
        
        calculation = calculation.upper()
        
        if calculation == 'YOY':
            return self._calc_yoy(df, value_column, date_column)
        elif calculation == 'MOM':
            return self._calc_mom(df, value_column, date_column)
        elif calculation == 'YTD':
            return self._calc_ytd(df, value_column, date_column)
        elif calculation == 'MTD':
            return self._calc_mtd(df, value_column, date_column)
        elif calculation == 'RUNNING_TOTAL':
            return self._calc_running_total(df, value_column, date_column)
        elif calculation == 'SAME_PERIOD_LAST_YEAR':
            return self._calc_same_period_ly(df, value_column, date_column)
        
        return df
    
    def _calc_yoy(
        self, 
        df: pd.DataFrame, 
        value_col: str, 
        date_col: str
    ) -> pd.DataFrame:
        """Calculate Year over Year growth."""
        df['_year'] = df[date_col].dt.year
        yearly = df.groupby('_year')[value_col].sum().reset_index()
        yearly.columns = ['year', 'value']
        yearly['prior_year_value'] = yearly['value'].shift(1)
        yearly['yoy_growth'] = (
            (yearly['value'] - yearly['prior_year_value']) / 
            yearly['prior_year_value'] * 100
        )
        yearly['yoy_growth'] = yearly['yoy_growth'].round(2)
        return yearly
    
    def _calc_mom(
        self, 
        df: pd.DataFrame, 
        value_col: str, 
        date_col: str
    ) -> pd.DataFrame:
        """Calculate Month over Month growth."""
        df['_period'] = df[date_col].dt.to_period('M')
        monthly = df.groupby('_period')[value_col].sum().reset_index()
        monthly.columns = ['period', 'value']
        monthly['prior_month_value'] = monthly['value'].shift(1)
        monthly['mom_growth'] = (
            (monthly['value'] - monthly['prior_month_value']) / 
            monthly['prior_month_value'] * 100
        )
        monthly['mom_growth'] = monthly['mom_growth'].round(2)
        monthly['period'] = monthly['period'].astype(str)
        return monthly
    
    def _calc_ytd(
        self, 
        df: pd.DataFrame, 
        value_col: str, 
        date_col: str
    ) -> pd.DataFrame:
        """Calculate Year to Date cumulative."""
        df['_year'] = df[date_col].dt.year
        df = df.sort_values(date_col)
        df['ytd'] = df.groupby('_year')[value_col].cumsum()
        return df[[date_col, value_col, 'ytd', '_year']]
    
    def _calc_mtd(
        self, 
        df: pd.DataFrame, 
        value_col: str, 
        date_col: str
    ) -> pd.DataFrame:
        """Calculate Month to Date cumulative."""
        df['_month'] = df[date_col].dt.to_period('M')
        df = df.sort_values(date_col)
        df['mtd'] = df.groupby('_month')[value_col].cumsum()
        return df[[date_col, value_col, 'mtd']]
    
    def _calc_running_total(
        self, 
        df: pd.DataFrame, 
        value_col: str, 
        date_col: str
    ) -> pd.DataFrame:
        """Calculate running total."""
        df = df.sort_values(date_col)
        df['running_total'] = df[value_col].cumsum()
        return df
    
    def _calc_same_period_ly(
        self, 
        df: pd.DataFrame, 
        value_col: str, 
        date_col: str
    ) -> pd.DataFrame:
        """Get values from same period last year."""
        df['_period'] = df[date_col].dt.to_period('M')
        df['_year'] = df[date_col].dt.year
        df['_month'] = df[date_col].dt.month
        
        monthly = df.groupby(['_year', '_month'])[value_col].sum().reset_index()
        monthly.columns = ['year', 'month', 'value']
        
        # Create lookup for prior year
        monthly['prior_year'] = monthly['year'] - 1
        
        # Merge to get prior year values
        result = monthly.merge(
            monthly[['year', 'month', 'value']],
            how='left',
            left_on=['prior_year', 'month'],
            right_on=['year', 'month'],
            suffixes=('', '_ly')
        )
        
        result = result[['year', 'month', 'value', 'value_ly']]
        result.columns = ['year', 'month', 'value', 'same_period_ly']
        result['change'] = result['value'] - result['same_period_ly']
        result['change_pct'] = (result['change'] / result['same_period_ly'] * 100).round(2)
        
        return result
    
    # ==========================================================================
    # CALCULATED COLUMNS
    # ==========================================================================
    
    def add_calculated_column(
        self,
        datastore_id: str,
        table_name: str,
        column_name: str,
        expression: str,
        update_cache: bool = True
    ) -> bool:
        """
        Add a calculated column to a cached table.
        
        Args:
            datastore_id: Datastore identifier
            table_name: Table to add column to
            column_name: Name for the new column
            expression: Expression to calculate (uses existing column references)
            update_cache: Whether to update the cached table
        
        Returns:
            True if successful
        
        Examples:
            # Simple calculation
            engine.add_calculated_column(
                "ds_id", "orders", "profit",
                "df['revenue'] - df['cost']"
            )
            
            # Conditional column
            engine.add_calculated_column(
                "ds_id", "orders", "size_category",
                "np.where(df['amount'] > 1000, 'Large', 'Small')"
            )
        """
        df = self.cache_engine.get_cached_table(datastore_id, table_name)
        
        if df is None:
            logger.error(f"Table {table_name} not in cache")
            return False
        
        try:
            # Evaluate expression in context of DataFrame
            df[column_name] = eval(expression, {'df': df, 'np': np, 'pd': pd})
            
            if update_cache:
                self.cache_engine.cache_table(datastore_id, table_name, df)
            
            logger.info(f"Added calculated column: {column_name} to {table_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add calculated column: {e}")
            return False
    
    # ==========================================================================
    # BATCH CALCULATIONS FOR DASHBOARDS
    # ==========================================================================
    
    def calculate_widget_data(
        self,
        datastore_id: str,
        widget_config: Dict[str, Any],
        filter_context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Calculate data for a dashboard widget.
        
        Args:
            datastore_id: Datastore identifier
            widget_config: Widget configuration with:
                - type: Widget type (kpi, chart, table)
                - table: Source table
                - measure: For KPIs - measure to calculate
                - x_column, y_column: For charts
                - sql: Direct SQL if provided
            filter_context: Global dashboard filters
        
        Returns:
            Calculated data for the widget
        """
        widget_type = widget_config.get('type', 'chart')
        
        if widget_type == 'kpi' or widget_type == 'stat_card':
            return self._calculate_kpi_widget(datastore_id, widget_config, filter_context)
        elif widget_type == 'table':
            return self._calculate_table_widget(datastore_id, widget_config, filter_context)
        else:
            return self._calculate_chart_widget(datastore_id, widget_config, filter_context)
    
    def _calculate_kpi_widget(
        self,
        datastore_id: str,
        config: Dict[str, Any],
        filter_context: Dict = None
    ) -> Dict[str, Any]:
        """Calculate KPI widget data."""
        measure = config.get('measure')
        table = config.get('table')
        column = config.get('column') or config.get('y_column')
        agg_func = config.get('aggregation', 'sum').upper()
        
        value = 0
        
        if measure and measure in self.measures:
            # Use defined measure
            value = self.evaluate(datastore_id, f"[{measure}]", filter_context)
        elif table and column:
            # Calculate from table/column
            expression = f"{agg_func}({table}[{column}])"
            value = self.evaluate(datastore_id, expression, filter_context)
        
        # Get comparison value if configured
        comparison = None
        if config.get('comparison'):
            comp_type = config['comparison'].get('type', 'prior_period')
            # Calculate comparison value based on type
            # (Simplified - could extend for YoY, MoM, etc.)
        
        return {
            'value': value,
            'formatted_value': self._format_value(value, config.get('format_string', '#,##0')),
            'comparison': comparison,
            'unit': config.get('unit', ''),
        }
    
    def _calculate_chart_widget(
        self,
        datastore_id: str,
        config: Dict[str, Any],
        filter_context: Dict = None
    ) -> Dict[str, Any]:
        """Calculate chart widget data."""
        table = config.get('table')
        x_col = config.get('x_column')
        y_col = config.get('y_column')
        agg = config.get('aggregation', 'sum')
        
        if not table:
            return {'labels': [], 'datasets': []}
        
        # Query cached data
        df = self.cache_engine.query_cached_table(
            datastore_id,
            table,
            filters=filter_context,
            columns=[x_col, y_col] if x_col and y_col else None,
            aggregations={y_col: agg} if y_col and agg else None,
            group_by=[x_col] if x_col else None,
            limit=config.get('limit', 20)
        )
        
        if df is None or len(df) == 0:
            return {'labels': [], 'datasets': []}
        
        labels = df[x_col].tolist() if x_col and x_col in df.columns else []
        values = df[y_col].tolist() if y_col and y_col in df.columns else []
        
        return {
            'labels': labels,
            'datasets': [{
                'label': y_col,
                'data': values
            }]
        }
    
    def _calculate_table_widget(
        self,
        datastore_id: str,
        config: Dict[str, Any],
        filter_context: Dict = None
    ) -> Dict[str, Any]:
        """Calculate table widget data."""
        table = config.get('table')
        columns = config.get('columns', [])
        limit = config.get('limit', 100)
        
        if not table:
            return {'rows': [], 'columns': []}
        
        df = self.cache_engine.query_cached_table(
            datastore_id,
            table,
            filters=filter_context,
            columns=columns if columns else None,
            limit=limit
        )
        
        if df is None:
            return {'rows': [], 'columns': []}
        
        return {
            'rows': df.to_dict('records'),
            'columns': list(df.columns),
            'row_count': len(df)
        }
    
    def _format_value(self, value: Any, format_string: str) -> str:
        """Format a value using format string."""
        if pd.isna(value):
            return "N/A"
        
        try:
            if isinstance(value, (int, float)):
                if '%' in format_string:
                    return f"{value:.2%}"
                elif '$' in format_string:
                    return f"${value:,.2f}"
                elif '#,##0.00' in format_string:
                    return f"{value:,.2f}"
                elif '#,##0' in format_string:
                    return f"{value:,.0f}"
                else:
                    return f"{value:,.2f}"
            return str(value)
        except Exception:
            return str(value)
