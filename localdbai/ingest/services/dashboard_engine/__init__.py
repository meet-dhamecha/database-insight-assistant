"""
Power BI-like Dashboard Engine for Database Insight Assistant.

This module provides:
- AI-powered single-prompt dashboard generation
- DAX-like measure engine
- VertiPaq-style in-memory caching
- Portable dashboard files (.dbia format)
- Auto-refresh and data binding
"""

from .cache_engine import InMemoryCacheEngine, get_cache_engine
from .measure_engine import MeasureEngine, DAXMeasure
from .dashboard_generator import DashboardGenerator
from .dashboard_file import DashboardFile, DashboardExporter, DashboardImporter

__all__ = [
    'InMemoryCacheEngine',
    'get_cache_engine',
    'MeasureEngine',
    'DAXMeasure',
    'DashboardGenerator',
    'DashboardFile',
    'DashboardExporter',
    'DashboardImporter',
]
