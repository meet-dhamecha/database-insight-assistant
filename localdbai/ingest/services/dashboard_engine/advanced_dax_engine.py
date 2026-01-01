"""
Advanced DAX Formula Engine.

Implements comprehensive Power BI-style DAX formula building with:
- Advanced functions: CALCULATE, FILTER, ALL, RELATED, ALLEXCEPT
- Time intelligence: DATEADD, PARALLELPERIOD, SAMEPERIODLASTYEAR, DATESYTD
- Formula validation with detailed error messages
- Pre-built measure templates
- AI-powered formula generation with multi-LLM support

DAX Function Categories:
1. Aggregation: SUM, AVERAGE, COUNT, MIN, MAX, DISTINCTCOUNT
2. Filter: CALCULATE, FILTER, ALL, ALLEXCEPT, RELATED, RELATEDTABLE
3. Time Intelligence: DATEADD, PARALLELPERIOD, SAMEPERIODLASTYEAR, DATESYTD, DATESMTD
4. Logical: IF, SWITCH, AND, OR, NOT, IFERROR, ISBLANK
5. Math: DIVIDE, ABS, ROUND, FLOOR, CEILING, POWER
6. Text: CONCATENATE, LEFT, RIGHT, LEN, UPPER, LOWER
7. Statistical: STDEV, VAR, MEDIAN, PERCENTILE, RANKX
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# =============================================================================
# DAX FUNCTION DEFINITIONS
# =============================================================================

class DAXCategory(Enum):
    """DAX function categories."""
    AGGREGATION = "aggregation"
    FILTER = "filter"
    TIME_INTELLIGENCE = "time_intelligence"
    LOGICAL = "logical"
    MATH = "math"
    TEXT = "text"
    STATISTICAL = "statistical"
    TABLE = "table"


@dataclass
class DAXFunctionDef:
    """Definition of a DAX function."""
    name: str
    category: DAXCategory
    description: str
    syntax: str
    parameters: List[Dict[str, str]]  # [{"name": "...", "type": "...", "required": bool}]
    examples: List[str]
    return_type: str
    sql_template: Optional[str] = None  # SQL translation template
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category.value,
            "description": self.description,
            "syntax": self.syntax,
            "parameters": self.parameters,
            "examples": self.examples,
            "return_type": self.return_type,
        }


# Complete DAX Function Library
DAX_FUNCTIONS: Dict[str, DAXFunctionDef] = {
    # ==========================================================================
    # AGGREGATION FUNCTIONS
    # ==========================================================================
    "SUM": DAXFunctionDef(
        name="SUM",
        category=DAXCategory.AGGREGATION,
        description="Adds all the numbers in a column",
        syntax="SUM(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=["SUM(Sales[Amount])", "SUM(Orders[Quantity])"],
        return_type="number",
        sql_template="SUM({column})"
    ),
    "AVERAGE": DAXFunctionDef(
        name="AVERAGE",
        category=DAXCategory.AGGREGATION,
        description="Returns the average (arithmetic mean) of all numbers in a column",
        syntax="AVERAGE(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=["AVERAGE(Sales[Price])", "AVERAGE(Products[Rating])"],
        return_type="number",
        sql_template="AVG({column})"
    ),
    "COUNT": DAXFunctionDef(
        name="COUNT",
        category=DAXCategory.AGGREGATION,
        description="Counts the number of cells in a column that contain numbers",
        syntax="COUNT(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=["COUNT(Sales[OrderID])", "COUNT(Customers[Age])"],
        return_type="integer",
        sql_template="COUNT({column})"
    ),
    "COUNTROWS": DAXFunctionDef(
        name="COUNTROWS",
        category=DAXCategory.AGGREGATION,
        description="Counts the number of rows in a table",
        syntax="COUNTROWS(<table>)",
        parameters=[{"name": "table", "type": "table", "required": True}],
        examples=["COUNTROWS(Sales)", "COUNTROWS(FILTER(Sales, Sales[Amount] > 100))"],
        return_type="integer",
        sql_template="COUNT(*)"
    ),
    "DISTINCTCOUNT": DAXFunctionDef(
        name="DISTINCTCOUNT",
        category=DAXCategory.AGGREGATION,
        description="Counts the number of distinct values in a column",
        syntax="DISTINCTCOUNT(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=["DISTINCTCOUNT(Sales[CustomerID])", "DISTINCTCOUNT(Orders[ProductID])"],
        return_type="integer",
        sql_template="COUNT(DISTINCT {column})"
    ),
    "MIN": DAXFunctionDef(
        name="MIN",
        category=DAXCategory.AGGREGATION,
        description="Returns the minimum value in a column",
        syntax="MIN(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=["MIN(Sales[Date])", "MIN(Products[Price])"],
        return_type="any",
        sql_template="MIN({column})"
    ),
    "MAX": DAXFunctionDef(
        name="MAX",
        category=DAXCategory.AGGREGATION,
        description="Returns the maximum value in a column",
        syntax="MAX(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=["MAX(Sales[Date])", "MAX(Products[Price])"],
        return_type="any",
        sql_template="MAX({column})"
    ),
    
    # ==========================================================================
    # FILTER FUNCTIONS
    # ==========================================================================
    "CALCULATE": DAXFunctionDef(
        name="CALCULATE",
        category=DAXCategory.FILTER,
        description="Evaluates an expression in a modified filter context",
        syntax="CALCULATE(<expression>, <filter1>, <filter2>, ...)",
        parameters=[
            {"name": "expression", "type": "expression", "required": True},
            {"name": "filter1", "type": "filter", "required": False},
            {"name": "filter2", "type": "filter", "required": False},
        ],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), Sales[Region] = \"West\")",
            "CALCULATE([Total Sales], FILTER(ALL(Sales), Sales[Year] = 2024))",
            "CALCULATE(SUM(Sales[Amount]), ALL(Sales[Category]))",
        ],
        return_type="any"
    ),
    "FILTER": DAXFunctionDef(
        name="FILTER",
        category=DAXCategory.FILTER,
        description="Returns a table that represents a subset of another table",
        syntax="FILTER(<table>, <filter_expression>)",
        parameters=[
            {"name": "table", "type": "table", "required": True},
            {"name": "filter_expression", "type": "boolean", "required": True},
        ],
        examples=[
            "FILTER(Sales, Sales[Amount] > 1000)",
            "FILTER(Products, Products[Category] = \"Electronics\")",
        ],
        return_type="table"
    ),
    "ALL": DAXFunctionDef(
        name="ALL",
        category=DAXCategory.FILTER,
        description="Returns all rows in a table or all values in a column, ignoring any filters",
        syntax="ALL(<table_or_column>)",
        parameters=[{"name": "table_or_column", "type": "any", "required": True}],
        examples=[
            "ALL(Sales)",
            "ALL(Sales[Category])",
            "CALCULATE(SUM(Sales[Amount]), ALL(Sales))",
        ],
        return_type="table"
    ),
    "ALLEXCEPT": DAXFunctionDef(
        name="ALLEXCEPT",
        category=DAXCategory.FILTER,
        description="Removes all filters except for those on specified columns",
        syntax="ALLEXCEPT(<table>, <column1>, <column2>, ...)",
        parameters=[
            {"name": "table", "type": "table", "required": True},
            {"name": "column1", "type": "column", "required": True},
        ],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), ALLEXCEPT(Sales, Sales[Region]))",
        ],
        return_type="table"
    ),
    "RELATED": DAXFunctionDef(
        name="RELATED",
        category=DAXCategory.FILTER,
        description="Returns a related value from another table",
        syntax="RELATED(<column>)",
        parameters=[{"name": "column", "type": "column", "required": True}],
        examples=[
            "RELATED(Products[ProductName])",
            "RELATED(Customers[Country])",
        ],
        return_type="any"
    ),
    "RELATEDTABLE": DAXFunctionDef(
        name="RELATEDTABLE",
        category=DAXCategory.FILTER,
        description="Returns a table that's related to the current row",
        syntax="RELATEDTABLE(<table>)",
        parameters=[{"name": "table", "type": "table", "required": True}],
        examples=[
            "COUNTROWS(RELATEDTABLE(Sales))",
        ],
        return_type="table"
    ),
    
    # ==========================================================================
    # TIME INTELLIGENCE FUNCTIONS
    # ==========================================================================
    "DATEADD": DAXFunctionDef(
        name="DATEADD",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Moves dates forward or backward by a specified interval",
        syntax="DATEADD(<dates>, <number_of_intervals>, <interval>)",
        parameters=[
            {"name": "dates", "type": "column", "required": True},
            {"name": "number_of_intervals", "type": "integer", "required": True},
            {"name": "interval", "type": "string", "required": True},  # DAY, MONTH, QUARTER, YEAR
        ],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), DATEADD(Calendar[Date], -1, YEAR))",
            "CALCULATE([Total Sales], DATEADD(Calendar[Date], -1, MONTH))",
        ],
        return_type="table"
    ),
    "PARALLELPERIOD": DAXFunctionDef(
        name="PARALLELPERIOD",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns a table with dates shifted by the specified interval",
        syntax="PARALLELPERIOD(<dates>, <number_of_intervals>, <interval>)",
        parameters=[
            {"name": "dates", "type": "column", "required": True},
            {"name": "number_of_intervals", "type": "integer", "required": True},
            {"name": "interval", "type": "string", "required": True},
        ],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), PARALLELPERIOD(Calendar[Date], -1, MONTH))",
        ],
        return_type="table"
    ),
    "SAMEPERIODLASTYEAR": DAXFunctionDef(
        name="SAMEPERIODLASTYEAR",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns dates shifted back one year from the current dates",
        syntax="SAMEPERIODLASTYEAR(<dates>)",
        parameters=[{"name": "dates", "type": "column", "required": True}],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), SAMEPERIODLASTYEAR(Calendar[Date]))",
            "Sales LY := CALCULATE([Total Sales], SAMEPERIODLASTYEAR(Calendar[Date]))",
        ],
        return_type="table"
    ),
    "DATESYTD": DAXFunctionDef(
        name="DATESYTD",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns year-to-date dates from the dates column",
        syntax="DATESYTD(<dates>, [year_end_date])",
        parameters=[
            {"name": "dates", "type": "column", "required": True},
            {"name": "year_end_date", "type": "string", "required": False},
        ],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), DATESYTD(Calendar[Date]))",
            "Sales YTD := CALCULATE([Total Sales], DATESYTD(Calendar[Date]))",
        ],
        return_type="table"
    ),
    "DATESMTD": DAXFunctionDef(
        name="DATESMTD",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns month-to-date dates from the dates column",
        syntax="DATESMTD(<dates>)",
        parameters=[{"name": "dates", "type": "column", "required": True}],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), DATESMTD(Calendar[Date]))",
        ],
        return_type="table"
    ),
    "DATESQTD": DAXFunctionDef(
        name="DATESQTD",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns quarter-to-date dates from the dates column",
        syntax="DATESQTD(<dates>)",
        parameters=[{"name": "dates", "type": "column", "required": True}],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), DATESQTD(Calendar[Date]))",
        ],
        return_type="table"
    ),
    "PREVIOUSYEAR": DAXFunctionDef(
        name="PREVIOUSYEAR",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns all dates in the previous year from the dates column",
        syntax="PREVIOUSYEAR(<dates>)",
        parameters=[{"name": "dates", "type": "column", "required": True}],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), PREVIOUSYEAR(Calendar[Date]))",
        ],
        return_type="table"
    ),
    "PREVIOUSMONTH": DAXFunctionDef(
        name="PREVIOUSMONTH",
        category=DAXCategory.TIME_INTELLIGENCE,
        description="Returns all dates in the previous month from the dates column",
        syntax="PREVIOUSMONTH(<dates>)",
        parameters=[{"name": "dates", "type": "column", "required": True}],
        examples=[
            "CALCULATE(SUM(Sales[Amount]), PREVIOUSMONTH(Calendar[Date]))",
        ],
        return_type="table"
    ),
    
    # ==========================================================================
    # LOGICAL FUNCTIONS
    # ==========================================================================
    "IF": DAXFunctionDef(
        name="IF",
        category=DAXCategory.LOGICAL,
        description="Checks a condition and returns one value if TRUE, another if FALSE",
        syntax="IF(<logical_test>, <value_if_true>, <value_if_false>)",
        parameters=[
            {"name": "logical_test", "type": "boolean", "required": True},
            {"name": "value_if_true", "type": "any", "required": True},
            {"name": "value_if_false", "type": "any", "required": False},
        ],
        examples=[
            "IF(Sales[Amount] > 1000, \"High\", \"Low\")",
            "IF([Total Sales] > [Target], \"Met\", \"Not Met\")",
        ],
        return_type="any",
        sql_template="CASE WHEN {condition} THEN {true_value} ELSE {false_value} END"
    ),
    "SWITCH": DAXFunctionDef(
        name="SWITCH",
        category=DAXCategory.LOGICAL,
        description="Evaluates an expression against a list of values",
        syntax="SWITCH(<expression>, <value1>, <result1>, <value2>, <result2>, ..., <else>)",
        parameters=[
            {"name": "expression", "type": "any", "required": True},
            {"name": "value1", "type": "any", "required": True},
            {"name": "result1", "type": "any", "required": True},
        ],
        examples=[
            "SWITCH(Sales[Region], \"North\", 1, \"South\", 2, \"East\", 3, 0)",
        ],
        return_type="any"
    ),
    "IFERROR": DAXFunctionDef(
        name="IFERROR",
        category=DAXCategory.LOGICAL,
        description="Returns a value if the first expression is an error",
        syntax="IFERROR(<value>, <value_if_error>)",
        parameters=[
            {"name": "value", "type": "any", "required": True},
            {"name": "value_if_error", "type": "any", "required": True},
        ],
        examples=[
            "IFERROR(DIVIDE([Total Sales], [Total Units]), 0)",
        ],
        return_type="any"
    ),
    "ISBLANK": DAXFunctionDef(
        name="ISBLANK",
        category=DAXCategory.LOGICAL,
        description="Checks whether a value is blank",
        syntax="ISBLANK(<value>)",
        parameters=[{"name": "value", "type": "any", "required": True}],
        examples=[
            "IF(ISBLANK(Sales[Amount]), 0, Sales[Amount])",
        ],
        return_type="boolean",
        sql_template="{column} IS NULL"
    ),
    "AND": DAXFunctionDef(
        name="AND",
        category=DAXCategory.LOGICAL,
        description="Checks if both arguments are TRUE",
        syntax="AND(<logical1>, <logical2>)",
        parameters=[
            {"name": "logical1", "type": "boolean", "required": True},
            {"name": "logical2", "type": "boolean", "required": True},
        ],
        examples=["AND(Sales[Amount] > 100, Sales[Quantity] > 5)"],
        return_type="boolean"
    ),
    "OR": DAXFunctionDef(
        name="OR",
        category=DAXCategory.LOGICAL,
        description="Checks if either argument is TRUE",
        syntax="OR(<logical1>, <logical2>)",
        parameters=[
            {"name": "logical1", "type": "boolean", "required": True},
            {"name": "logical2", "type": "boolean", "required": True},
        ],
        examples=["OR(Sales[Region] = \"North\", Sales[Region] = \"South\")"],
        return_type="boolean"
    ),
    
    # ==========================================================================
    # MATH FUNCTIONS
    # ==========================================================================
    "DIVIDE": DAXFunctionDef(
        name="DIVIDE",
        category=DAXCategory.MATH,
        description="Performs division and returns alternate result on divide by zero",
        syntax="DIVIDE(<numerator>, <denominator>, [alternate_result])",
        parameters=[
            {"name": "numerator", "type": "number", "required": True},
            {"name": "denominator", "type": "number", "required": True},
            {"name": "alternate_result", "type": "number", "required": False},
        ],
        examples=[
            "DIVIDE([Total Sales], [Total Units], 0)",
            "Profit Margin := DIVIDE([Total Profit], [Total Revenue])",
        ],
        return_type="number",
        sql_template="CASE WHEN {denominator} = 0 THEN {alternate} ELSE {numerator} / {denominator} END"
    ),
    "ABS": DAXFunctionDef(
        name="ABS",
        category=DAXCategory.MATH,
        description="Returns the absolute value of a number",
        syntax="ABS(<number>)",
        parameters=[{"name": "number", "type": "number", "required": True}],
        examples=["ABS(Sales[Variance])"],
        return_type="number",
        sql_template="ABS({number})"
    ),
    "ROUND": DAXFunctionDef(
        name="ROUND",
        category=DAXCategory.MATH,
        description="Rounds a number to the specified number of digits",
        syntax="ROUND(<number>, <num_digits>)",
        parameters=[
            {"name": "number", "type": "number", "required": True},
            {"name": "num_digits", "type": "integer", "required": True},
        ],
        examples=["ROUND([Average Price], 2)"],
        return_type="number",
        sql_template="ROUND({number}, {digits})"
    ),
    
    # ==========================================================================
    # STATISTICAL FUNCTIONS
    # ==========================================================================
    "RANKX": DAXFunctionDef(
        name="RANKX",
        category=DAXCategory.STATISTICAL,
        description="Returns the ranking of a value in a column",
        syntax="RANKX(<table>, <expression>, [value], [order], [ties])",
        parameters=[
            {"name": "table", "type": "table", "required": True},
            {"name": "expression", "type": "expression", "required": True},
            {"name": "value", "type": "expression", "required": False},
            {"name": "order", "type": "integer", "required": False},  # 0=DESC, 1=ASC
            {"name": "ties", "type": "string", "required": False},  # SKIP, DENSE
        ],
        examples=[
            "RANKX(ALL(Products), [Total Sales])",
            "RANKX(ALL(Customers), SUM(Sales[Amount]), , DESC, DENSE)",
        ],
        return_type="integer"
    ),
    "PERCENTILE": DAXFunctionDef(
        name="PERCENTILE.INC",
        category=DAXCategory.STATISTICAL,
        description="Returns the k-th percentile of values in a column, inclusive",
        syntax="PERCENTILE.INC(<column>, <k>)",
        parameters=[
            {"name": "column", "type": "column", "required": True},
            {"name": "k", "type": "number", "required": True},  # 0 to 1
        ],
        examples=["PERCENTILE.INC(Sales[Amount], 0.95)"],
        return_type="number"
    ),
}


# =============================================================================
# MEASURE TEMPLATES
# =============================================================================

@dataclass
class MeasureTemplate:
    """Pre-built measure template."""
    name: str
    category: str
    description: str
    dax_expression: str
    required_columns: List[Dict[str, str]]  # [{"placeholder": "...", "type": "..."}]
    example: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "dax_expression": self.dax_expression,
            "required_columns": self.required_columns,
            "example": self.example,
        }


MEASURE_TEMPLATES: List[MeasureTemplate] = [
    # Growth Metrics
    MeasureTemplate(
        name="Year-over-Year Growth %",
        category="Time Intelligence",
        description="Calculates the percentage change compared to the same period last year",
        dax_expression="""
YoY Growth % := 
VAR CurrentValue = [Total {value_column}]
VAR PriorYearValue = CALCULATE([Total {value_column}], SAMEPERIODLASTYEAR({date_column}))
RETURN DIVIDE(CurrentValue - PriorYearValue, PriorYearValue) * 100""",
        required_columns=[
            {"placeholder": "value_column", "type": "numeric", "description": "The column to measure"},
            {"placeholder": "date_column", "type": "date", "description": "The date column for time comparison"},
        ],
        example="YoY Growth % := DIVIDE(SUM(Sales[Amount]) - CALCULATE(SUM(Sales[Amount]), SAMEPERIODLASTYEAR(Calendar[Date])), CALCULATE(SUM(Sales[Amount]), SAMEPERIODLASTYEAR(Calendar[Date]))) * 100"
    ),
    MeasureTemplate(
        name="Month-over-Month Growth %",
        category="Time Intelligence",
        description="Calculates the percentage change compared to the previous month",
        dax_expression="""
MoM Growth % := 
VAR CurrentValue = [Total {value_column}]
VAR PriorMonthValue = CALCULATE([Total {value_column}], DATEADD({date_column}, -1, MONTH))
RETURN DIVIDE(CurrentValue - PriorMonthValue, PriorMonthValue) * 100""",
        required_columns=[
            {"placeholder": "value_column", "type": "numeric"},
            {"placeholder": "date_column", "type": "date"},
        ],
        example="MoM Growth % := Calculate prior month comparison"
    ),
    MeasureTemplate(
        name="Year-to-Date Total",
        category="Time Intelligence",
        description="Running total from the beginning of the year",
        dax_expression="YTD {value_column} := CALCULATE(SUM({table}[{value_column}]), DATESYTD({date_column}))",
        required_columns=[
            {"placeholder": "table", "type": "table"},
            {"placeholder": "value_column", "type": "numeric"},
            {"placeholder": "date_column", "type": "date"},
        ],
        example="YTD Sales := CALCULATE(SUM(Sales[Amount]), DATESYTD(Calendar[Date]))"
    ),
    
    # Ratio Metrics
    MeasureTemplate(
        name="Market Share %",
        category="Ratio",
        description="Calculates percentage of total for a dimension",
        dax_expression="""
Market Share % := 
DIVIDE(
    SUM({table}[{value_column}]),
    CALCULATE(SUM({table}[{value_column}]), ALL({table}))
) * 100""",
        required_columns=[
            {"placeholder": "table", "type": "table"},
            {"placeholder": "value_column", "type": "numeric"},
        ],
        example="Market Share % := DIVIDE(SUM(Sales[Amount]), CALCULATE(SUM(Sales[Amount]), ALL(Sales))) * 100"
    ),
    MeasureTemplate(
        name="Profit Margin %",
        category="Ratio",
        description="Calculates profit as a percentage of revenue",
        dax_expression="Profit Margin % := DIVIDE(SUM({table}[{profit_column}]), SUM({table}[{revenue_column}])) * 100",
        required_columns=[
            {"placeholder": "table", "type": "table"},
            {"placeholder": "profit_column", "type": "numeric"},
            {"placeholder": "revenue_column", "type": "numeric"},
        ],
        example="Profit Margin % := DIVIDE(SUM(Sales[Profit]), SUM(Sales[Revenue])) * 100"
    ),
    
    # Running Totals
    MeasureTemplate(
        name="Running Total",
        category="Cumulative",
        description="Cumulative sum that increases over time",
        dax_expression="""
Running Total := 
CALCULATE(
    SUM({table}[{value_column}]),
    FILTER(ALL({date_table}), {date_table}[{date_column}] <= MAX({date_table}[{date_column}]))
)""",
        required_columns=[
            {"placeholder": "table", "type": "table"},
            {"placeholder": "value_column", "type": "numeric"},
            {"placeholder": "date_table", "type": "table"},
            {"placeholder": "date_column", "type": "date"},
        ],
        example="Running Total Sales := CALCULATE(SUM(Sales[Amount]), FILTER(ALL(Calendar), Calendar[Date] <= MAX(Calendar[Date])))"
    ),
    
    # Ranking
    MeasureTemplate(
        name="Top N Rank",
        category="Ranking",
        description="Ranks items by a measure value",
        dax_expression="Rank := RANKX(ALL({dimension_table}[{dimension_column}]), [Total {value_column}], , DESC, DENSE)",
        required_columns=[
            {"placeholder": "dimension_table", "type": "table"},
            {"placeholder": "dimension_column", "type": "column"},
            {"placeholder": "value_column", "type": "numeric"},
        ],
        example="Product Rank := RANKX(ALL(Products[ProductName]), [Total Sales], , DESC, DENSE)"
    ),
    
    # Conditional Metrics
    MeasureTemplate(
        name="Conditional Total",
        category="Conditional",
        description="Sum only when a condition is met",
        dax_expression="Conditional Total := CALCULATE(SUM({table}[{value_column}]), {table}[{filter_column}] = \"{filter_value}\")",
        required_columns=[
            {"placeholder": "table", "type": "table"},
            {"placeholder": "value_column", "type": "numeric"},
            {"placeholder": "filter_column", "type": "column"},
            {"placeholder": "filter_value", "type": "string"},
        ],
        example="North Region Sales := CALCULATE(SUM(Sales[Amount]), Sales[Region] = \"North\")"
    ),
    
    # KPI Calculations
    MeasureTemplate(
        name="KPI Status",
        category="KPI",
        description="Returns a status indicator based on target comparison",
        dax_expression="""
KPI Status := 
SWITCH(
    TRUE(),
    [Actual] >= [Target] * 1.1, "Above Target",
    [Actual] >= [Target], "On Target",
    [Actual] >= [Target] * 0.9, "Near Target",
    "Below Target"
)""",
        required_columns=[
            {"placeholder": "Actual", "type": "measure"},
            {"placeholder": "Target", "type": "measure"},
        ],
        example="KPI Status := SWITCH(TRUE(), [Total Sales] >= [Target Sales] * 1.1, \"Above\", ...)"
    ),
    
    # Average Metrics
    MeasureTemplate(
        name="Moving Average",
        category="Statistical",
        description="Rolling average over a specified number of periods",
        dax_expression="""
Moving Avg ({periods} Period) := 
AVERAGEX(
    DATESINPERIOD({date_table}[{date_column}], MAX({date_table}[{date_column}]), -{periods}, DAY),
    [Total {value_column}]
)""",
        required_columns=[
            {"placeholder": "date_table", "type": "table"},
            {"placeholder": "date_column", "type": "date"},
            {"placeholder": "value_column", "type": "numeric"},
            {"placeholder": "periods", "type": "integer"},
        ],
        example="7-Day Moving Avg := AVERAGEX(DATESINPERIOD(Calendar[Date], MAX(Calendar[Date]), -7, DAY), [Total Sales])"
    ),
]


# =============================================================================
# FORMULA VALIDATION
# =============================================================================

@dataclass
class ValidationError:
    """Represents a validation error in a DAX formula."""
    error_type: str  # syntax, reference, type, function
    message: str
    position: Optional[int] = None
    length: Optional[int] = None
    suggestion: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_type": self.error_type,
            "message": self.message,
            "position": self.position,
            "length": self.length,
            "suggestion": self.suggestion,
        }


@dataclass
class ValidationResult:
    """Result of DAX formula validation."""
    is_valid: bool
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationError] = field(default_factory=list)
    parsed_structure: Optional[Dict] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": [w.to_dict() for w in self.warnings],
            "parsed_structure": self.parsed_structure,
        }


class DAXValidator:
    """Validates DAX formulas and provides detailed error messages."""
    
    def __init__(self, available_tables: List[str] = None, table_columns: Dict[str, List[str]] = None):
        self.available_tables = available_tables or []
        self.table_columns = table_columns or {}
        self.function_names = set(DAX_FUNCTIONS.keys())
    
    def validate(self, expression: str) -> ValidationResult:
        """Validate a DAX expression."""
        errors = []
        warnings = []
        
        if not expression or not expression.strip():
            errors.append(ValidationError(
                error_type="syntax",
                message="Expression cannot be empty",
                position=0,
            ))
            return ValidationResult(is_valid=False, errors=errors)
        
        # Check for balanced parentheses
        paren_errors = self._check_parentheses(expression)
        errors.extend(paren_errors)
        
        # Check for balanced brackets
        bracket_errors = self._check_brackets(expression)
        errors.extend(bracket_errors)
        
        # Validate function names
        func_errors = self._validate_functions(expression)
        errors.extend(func_errors)
        
        # Validate table/column references
        ref_errors, ref_warnings = self._validate_references(expression)
        errors.extend(ref_errors)
        warnings.extend(ref_warnings)
        
        # Parse structure for syntax highlighting
        parsed = self._parse_structure(expression)
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            parsed_structure=parsed,
        )
    
    def _check_parentheses(self, expression: str) -> List[ValidationError]:
        """Check for balanced parentheses."""
        errors = []
        count = 0
        last_open = -1
        
        for i, char in enumerate(expression):
            if char == '(':
                count += 1
                last_open = i
            elif char == ')':
                count -= 1
                if count < 0:
                    errors.append(ValidationError(
                        error_type="syntax",
                        message="Unmatched closing parenthesis",
                        position=i,
                        length=1,
                        suggestion="Remove this parenthesis or add a matching opening parenthesis",
                    ))
                    count = 0  # Reset to continue checking
        
        if count > 0:
            errors.append(ValidationError(
                error_type="syntax",
                message=f"Missing {count} closing parenthesis(es)",
                position=last_open,
                length=1,
                suggestion="Add closing parenthesis(es)",
            ))
        
        return errors
    
    def _check_brackets(self, expression: str) -> List[ValidationError]:
        """Check for balanced square brackets."""
        errors = []
        count = 0
        last_open = -1
        
        for i, char in enumerate(expression):
            if char == '[':
                count += 1
                last_open = i
            elif char == ']':
                count -= 1
                if count < 0:
                    errors.append(ValidationError(
                        error_type="syntax",
                        message="Unmatched closing bracket",
                        position=i,
                        length=1,
                    ))
                    count = 0
        
        if count > 0:
            errors.append(ValidationError(
                error_type="syntax",
                message=f"Missing {count} closing bracket(s)",
                position=last_open,
                length=1,
            ))
        
        return errors
    
    def _validate_functions(self, expression: str) -> List[ValidationError]:
        """Validate function names."""
        errors = []
        
        # Find all function-like patterns: WORD(
        pattern = r'\b([A-Z_][A-Z0-9_\.]*)\s*\('
        matches = list(re.finditer(pattern, expression, re.IGNORECASE))
        
        for match in matches:
            func_name = match.group(1).upper()
            pos = match.start(1)
            
            if func_name not in self.function_names:
                # Try to find similar function names
                similar = self._find_similar_functions(func_name)
                suggestion = f"Did you mean: {', '.join(similar)}?" if similar else None
                
                errors.append(ValidationError(
                    error_type="function",
                    message=f"Unknown function '{func_name}'",
                    position=pos,
                    length=len(func_name),
                    suggestion=suggestion,
                ))
        
        return errors
    
    def _validate_references(self, expression: str) -> Tuple[List[ValidationError], List[ValidationError]]:
        """Validate table and column references."""
        errors = []
        warnings = []
        
        # Find Table[Column] patterns
        pattern = r'(\w+)\s*\[\s*(\w+)\s*\]'
        matches = list(re.finditer(pattern, expression))
        
        for match in matches:
            table_name = match.group(1)
            column_name = match.group(2)
            pos = match.start()
            
            if self.available_tables and table_name not in self.available_tables:
                warnings.append(ValidationError(
                    error_type="reference",
                    message=f"Table '{table_name}' not found in schema",
                    position=pos,
                    length=len(table_name),
                    suggestion=f"Available tables: {', '.join(self.available_tables[:5])}",
                ))
            elif table_name in self.table_columns:
                if column_name not in self.table_columns[table_name]:
                    available = self.table_columns[table_name][:5]
                    warnings.append(ValidationError(
                        error_type="reference",
                        message=f"Column '{column_name}' not found in table '{table_name}'",
                        position=pos + len(table_name) + 1,
                        length=len(column_name),
                        suggestion=f"Available columns: {', '.join(available)}",
                    ))
        
        return errors, warnings
    
    def _find_similar_functions(self, name: str, max_results: int = 3) -> List[str]:
        """Find similar function names using edit distance."""
        name_upper = name.upper()
        
        # Simple similarity: starts with same letters or contains the name
        similar = []
        for func_name in self.function_names:
            if func_name.startswith(name_upper[:2]):
                similar.append(func_name)
            elif name_upper in func_name:
                similar.append(func_name)
        
        return similar[:max_results]
    
    def _parse_structure(self, expression: str) -> Dict[str, Any]:
        """Parse expression structure for syntax highlighting."""
        tokens = []
        
        # Functions
        for match in re.finditer(r'\b([A-Z_][A-Z0-9_\.]*)\s*\(', expression, re.IGNORECASE):
            tokens.append({
                "type": "function",
                "value": match.group(1),
                "start": match.start(1),
                "end": match.end(1),
            })
        
        # Table[Column] references
        for match in re.finditer(r'(\w+)\s*\[\s*(\w+)\s*\]', expression):
            tokens.append({
                "type": "table",
                "value": match.group(1),
                "start": match.start(1),
                "end": match.end(1),
            })
            tokens.append({
                "type": "column",
                "value": match.group(2),
                "start": match.start(2),
                "end": match.end(2),
            })
        
        # Measure references [Measure]
        for match in re.finditer(r'\[\s*([^\]]+)\s*\]', expression):
            tokens.append({
                "type": "measure",
                "value": match.group(1),
                "start": match.start(1),
                "end": match.end(1),
            })
        
        # Numbers
        for match in re.finditer(r'\b(\d+\.?\d*)\b', expression):
            tokens.append({
                "type": "number",
                "value": match.group(1),
                "start": match.start(1),
                "end": match.end(1),
            })
        
        # Strings
        for match in re.finditer(r'"([^"]*)"', expression):
            tokens.append({
                "type": "string",
                "value": match.group(1),
                "start": match.start(),
                "end": match.end(),
            })
        
        return {"tokens": tokens}


# =============================================================================
# AI FORMULA GENERATOR WITH MULTI-LLM SUPPORT
# =============================================================================

class DAXFormulaGenerator:
    """
    AI-powered DAX formula generator with multi-LLM support.
    
    Uses systematic LLM routing:
    1. Primary: Gemini for complex formulas
    2. Secondary: Groq for fast generation
    3. Fallback: OpenRouter for when both fail
    """
    
    def __init__(self):
        self._llm_manager = None
    
    @property
    def llm_manager(self):
        if self._llm_manager is None:
            try:
                from ..agents.llm_providers import get_llm_manager
                self._llm_manager = get_llm_manager()
            except Exception as e:
                logger.error(f"Failed to get LLM manager: {e}")
        return self._llm_manager
    
    def generate_formula(
        self,
        description: str,
        table_schema: Dict[str, List[Dict[str, str]]],
        existing_measures: List[str] = None,
        preferred_provider: str = None,
    ) -> Dict[str, Any]:
        """
        Generate a DAX formula from natural language description.
        
        Uses multi-LLM routing for reliability:
        1. Parse complexity of request
        2. Route to appropriate LLM provider
        3. Generate and validate formula
        4. Fallback to other providers on failure
        
        Args:
            description: Natural language description of the measure
            table_schema: Dict of table names to column definitions
            existing_measures: List of already defined measure names
            preferred_provider: Force a specific provider
            
        Returns:
            Dict with formula, explanation, and metadata
        """
        if not self.llm_manager:
            return {
                "success": False,
                "error": "LLM system not available",
                "formula": None,
            }
        
        # Build context for LLM
        schema_text = self._build_schema_context(table_schema)
        measures_text = ", ".join(existing_measures) if existing_measures else "None"
        
        # Get function reference
        functions_text = self._build_function_reference()
        
        prompt = f"""You are an expert Power BI DAX formula developer.

TASK: Generate a DAX formula based on this description:
"{description}"

AVAILABLE TABLES AND COLUMNS:
{schema_text}

EXISTING MEASURES:
{measures_text}

AVAILABLE DAX FUNCTIONS:
{functions_text}

RULES:
1. Use correct DAX syntax: TableName[ColumnName] for columns
2. Use [MeasureName] for referencing other measures
3. Use DIVIDE() instead of / to handle division by zero
4. For time intelligence, use proper functions like SAMEPERIODLASTYEAR, DATEADD
5. Optimize for readability

Respond with JSON:
{{
    "measure_name": "Descriptive Measure Name",
    "formula": "Complete DAX formula",
    "explanation": "Brief explanation of what this measure does",
    "category": "One of: Aggregation, Time Intelligence, Ratio, Cumulative, Ranking, Conditional, KPI",
    "dependencies": ["List of other measures this depends on"]
}}
"""
        
        try:
            from ..agents.llm_providers import Message, MessageRole, LLMConfig, LLMProvider
            
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are an expert Power BI DAX formula developer. Always respond with valid JSON."),
                Message(role=MessageRole.USER, content=prompt),
            ]
            
            # Determine provider based on complexity
            if preferred_provider:
                provider = LLMProvider[preferred_provider.upper()] if hasattr(LLMProvider, preferred_provider.upper()) else None
            else:
                provider = self._select_provider_by_complexity(description)
            
            response = self.llm_manager.chat(
                messages,
                config=LLMConfig(temperature=0.3, max_tokens=2000),
                provider=provider,
                fallback=True,  # Enable automatic fallback
            )
            
            # Parse response
            result = response.to_json()
            
            if "raw" in result:
                # Failed to parse JSON, try to extract
                result = self._extract_formula_from_text(response.content)
            
            result["success"] = True
            result["provider_used"] = response.provider
            result["model_used"] = response.model
            
            # Validate the generated formula
            if result.get("formula"):
                validator = DAXValidator(
                    available_tables=list(table_schema.keys()),
                    table_columns={t: [c["name"] for c in cols] for t, cols in table_schema.items()}
                )
                validation = validator.validate(result["formula"])
                result["validation"] = validation.to_dict()
            
            return result
            
        except Exception as e:
            logger.exception("Formula generation failed")
            return {
                "success": False,
                "error": str(e),
                "formula": None,
            }
    
    def _select_provider_by_complexity(self, description: str):
        """Select LLM provider based on query complexity."""
        from ..agents.llm_providers import LLMProvider
        
        # Complex queries → Gemini (best reasoning)
        complex_keywords = ["year over year", "yoy", "compare", "correlation", "trend", "forecast", "ranking", "percentile"]
        if any(kw in description.lower() for kw in complex_keywords):
            return LLMProvider.GEMINI
        
        # Simple queries → Groq (fastest)
        simple_keywords = ["total", "sum", "average", "count", "max", "min"]
        if any(kw in description.lower() for kw in simple_keywords):
            return LLMProvider.GROQ
        
        # Default to auto-selection
        return None
    
    def _build_schema_context(self, table_schema: Dict[str, List[Dict]]) -> str:
        """Build schema context string for LLM."""
        lines = []
        for table_name, columns in table_schema.items():
            col_strs = []
            for col in columns[:15]:  # Limit columns per table
                col_type = col.get("type", "unknown")
                col_strs.append(f"  - {col['name']} ({col_type})")
            lines.append(f"Table: {table_name}")
            lines.extend(col_strs)
            lines.append("")
        return "\n".join(lines)
    
    def _build_function_reference(self) -> str:
        """Build abbreviated function reference."""
        categories = {}
        for name, func in DAX_FUNCTIONS.items():
            cat = func.category.value
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(f"{name}({', '.join(p['name'] for p in func.parameters)})")
        
        lines = []
        for cat, funcs in categories.items():
            lines.append(f"{cat.upper()}: {', '.join(funcs[:5])}")
        return "\n".join(lines)
    
    def _extract_formula_from_text(self, text: str) -> Dict[str, Any]:
        """Try to extract formula from unstructured text."""
        result = {"formula": None, "explanation": text}
        
        # Try to find DAX pattern
        patterns = [
            r':=\s*(.+?)(?:\n|$)',  # Measure := Formula
            r'`(.+?)`',  # Code block
            r'formula[:\s]+(.+?)(?:\n|$)',  # "formula: ..."
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                result["formula"] = match.group(1).strip()
                break
        
        return result
    
    def get_suggestions(
        self,
        partial_formula: str,
        cursor_position: int,
        table_schema: Dict[str, List[Dict]] = None,
    ) -> List[Dict[str, str]]:
        """
        Get autocomplete suggestions for a partial formula.
        
        Args:
            partial_formula: The current formula text
            cursor_position: Current cursor position
            table_schema: Available tables and columns
            
        Returns:
            List of suggestions with type, value, and description
        """
        suggestions = []
        
        # Get text before cursor
        text_before = partial_formula[:cursor_position]
        
        # Check if we're inside a function parameter
        last_open_paren = text_before.rfind('(')
        last_close_paren = text_before.rfind(')')
        in_function = last_open_paren > last_close_paren
        
        # Check if we're after a table name (for column suggestions)
        table_match = re.search(r'(\w+)\s*\[\s*$', text_before)
        if table_match and table_schema:
            table_name = table_match.group(1)
            if table_name in table_schema:
                for col in table_schema[table_name]:
                    suggestions.append({
                        "type": "column",
                        "value": col["name"],
                        "display": f"{col['name']} ({col.get('type', 'unknown')})",
                        "description": f"Column from {table_name}",
                    })
                return suggestions
        
        # Check for function name completion
        func_match = re.search(r'\b([A-Z]+)$', text_before, re.IGNORECASE)
        if func_match:
            prefix = func_match.group(1).upper()
            for name, func in DAX_FUNCTIONS.items():
                if name.startswith(prefix):
                    suggestions.append({
                        "type": "function",
                        "value": func.syntax,
                        "display": name,
                        "description": func.description,
                    })
        
        # If no specific context, suggest tables
        if not suggestions and table_schema:
            for table_name in table_schema.keys():
                suggestions.append({
                    "type": "table",
                    "value": table_name,
                    "display": table_name,
                    "description": f"Table with {len(table_schema[table_name])} columns",
                })
        
        return suggestions[:15]  # Limit to 15 suggestions


# =============================================================================
# ADVANCED DAX ENGINE (MAIN CLASS)
# =============================================================================

class AdvancedDAXEngine:
    """
    Advanced DAX Formula Engine combining all capabilities.
    
    Features:
    - Formula validation with detailed errors
    - AI-powered formula generation (multi-LLM)
    - Pre-built measure templates
    - Autocomplete suggestions
    - Formula execution
    """
    
    def __init__(self, cache_engine=None):
        self.validator = DAXValidator()
        self.generator = DAXFormulaGenerator()
        self.templates = MEASURE_TEMPLATES
        self.functions = DAX_FUNCTIONS
        
        # Import measure engine for execution
        try:
            from .measure_engine import MeasureEngine
            self.measure_engine = MeasureEngine(cache_engine)
        except Exception:
            self.measure_engine = None
    
    def set_schema(self, tables: List[str], table_columns: Dict[str, List[str]]):
        """Update schema information for validation."""
        self.validator.available_tables = tables
        self.validator.table_columns = table_columns
    
    def validate_formula(self, expression: str) -> Dict[str, Any]:
        """Validate a DAX formula."""
        result = self.validator.validate(expression)
        return result.to_dict()
    
    def generate_formula(
        self,
        description: str,
        table_schema: Dict[str, List[Dict]],
        existing_measures: List[str] = None,
        provider: str = None,
    ) -> Dict[str, Any]:
        """Generate a DAX formula from description."""
        return self.generator.generate_formula(
            description=description,
            table_schema=table_schema,
            existing_measures=existing_measures,
            preferred_provider=provider,
        )
    
    def get_templates(self, category: str = None) -> List[Dict[str, Any]]:
        """Get measure templates, optionally filtered by category."""
        templates = self.templates
        if category:
            templates = [t for t in templates if t.category.lower() == category.lower()]
        return [t.to_dict() for t in templates]
    
    def get_functions(self, category: str = None) -> List[Dict[str, Any]]:
        """Get DAX function definitions, optionally filtered by category."""
        functions = list(self.functions.values())
        if category:
            cat_enum = DAXCategory(category.lower())
            functions = [f for f in functions if f.category == cat_enum]
        return [f.to_dict() for f in functions]
    
    def get_autocomplete(
        self,
        partial_formula: str,
        cursor_position: int,
        table_schema: Dict[str, List[Dict]] = None,
    ) -> List[Dict[str, str]]:
        """Get autocomplete suggestions."""
        return self.generator.get_suggestions(
            partial_formula=partial_formula,
            cursor_position=cursor_position,
            table_schema=table_schema,
        )
    
    def execute_formula(
        self,
        datastore_id: str,
        expression: str,
        filter_context: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Execute a DAX formula and return results."""
        if not self.measure_engine:
            return {"success": False, "error": "Measure engine not available"}
        
        try:
            result = self.measure_engine.evaluate(
                datastore_id=datastore_id,
                expression=expression,
                filter_context=filter_context,
            )
            return {
                "success": True,
                "value": result,
                "formatted": self._format_result(result),
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }
    
    def _format_result(self, value: Any) -> str:
        """Format a result value for display."""
        if isinstance(value, (int, float)):
            if abs(value) >= 1_000_000:
                return f"{value/1_000_000:.2f}M"
            elif abs(value) >= 1_000:
                return f"{value/1_000:.2f}K"
            else:
                return f"{value:,.2f}"
        return str(value)
    
    def get_time_intelligence_wizard(self) -> Dict[str, Any]:
        """Get time intelligence function wizard configuration."""
        return {
            "functions": [
                {
                    "name": "SAMEPERIODLASTYEAR",
                    "description": "Returns dates shifted back one year",
                    "template": "CALCULATE([{measure}], SAMEPERIODLASTYEAR({date_column}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                    ],
                },
                {
                    "name": "DATEADD",
                    "description": "Shift dates by a specified interval",
                    "template": "CALCULATE([{measure}], DATEADD({date_column}, {offset}, {interval}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                        {"name": "offset", "type": "integer", "required": True, "default": -1},
                        {"name": "interval", "type": "enum", "required": True, "options": ["DAY", "MONTH", "QUARTER", "YEAR"]},
                    ],
                },
                {
                    "name": "PARALLELPERIOD",
                    "description": "Returns parallel period dates",
                    "template": "CALCULATE([{measure}], PARALLELPERIOD({date_column}, {offset}, {interval}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                        {"name": "offset", "type": "integer", "required": True, "default": -1},
                        {"name": "interval", "type": "enum", "required": True, "options": ["MONTH", "QUARTER", "YEAR"]},
                    ],
                },
                {
                    "name": "DATESYTD",
                    "description": "Year-to-Date cumulative",
                    "template": "CALCULATE([{measure}], DATESYTD({date_column}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                    ],
                },
                {
                    "name": "DATESMTD",
                    "description": "Month-to-Date cumulative",
                    "template": "CALCULATE([{measure}], DATESMTD({date_column}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                    ],
                },
                {
                    "name": "PREVIOUSYEAR",
                    "description": "Previous year's dates",
                    "template": "CALCULATE([{measure}], PREVIOUSYEAR({date_column}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                    ],
                },
                {
                    "name": "PREVIOUSMONTH",
                    "description": "Previous month's dates",
                    "template": "CALCULATE([{measure}], PREVIOUSMONTH({date_column}))",
                    "parameters": [
                        {"name": "measure", "type": "measure", "required": True},
                        {"name": "date_column", "type": "date_column", "required": True},
                    ],
                },
            ],
            "presets": [
                {
                    "name": "Year-over-Year Growth",
                    "description": "Compare current period to same period last year",
                    "formula": """
YoY Growth := 
VAR Current = [{measure}]
VAR LastYear = CALCULATE([{measure}], SAMEPERIODLASTYEAR({date_column}))
RETURN DIVIDE(Current - LastYear, LastYear) * 100""",
                },
                {
                    "name": "Month-over-Month Growth",
                    "description": "Compare current month to previous month",
                    "formula": """
MoM Growth := 
VAR Current = [{measure}]  
VAR LastMonth = CALCULATE([{measure}], DATEADD({date_column}, -1, MONTH))
RETURN DIVIDE(Current - LastMonth, LastMonth) * 100""",
                },
                {
                    "name": "Rolling 12 Month Average",
                    "description": "Average of last 12 months",
                    "formula": """
Rolling 12M Avg := 
AVERAGEX(
    DATESINPERIOD({date_column}, MAX({date_column}), -12, MONTH),
    [{measure}]
)""",
                },
            ],
        }


# Singleton instance
_advanced_dax_engine: Optional[AdvancedDAXEngine] = None


def get_advanced_dax_engine() -> AdvancedDAXEngine:
    """Get the global Advanced DAX Engine instance."""
    global _advanced_dax_engine
    if _advanced_dax_engine is None:
        _advanced_dax_engine = AdvancedDAXEngine()
    return _advanced_dax_engine
