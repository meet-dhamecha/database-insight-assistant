"""
Dashboard File Format (.dbia) - Database Insight AI Dashboard.

Implements Power BI .pbix-like portable dashboard files:
- Complete dashboard definition
- Data model with relationships
- DAX measures
- Cached data (optional)
- Theme and formatting

File Structure:
- ZIP archive containing:
  - dashboard.json: Main dashboard configuration
  - data_model.json: Tables, relationships, measures
  - cache/: Optional cached data in parquet format
  - theme.json: Visual theme settings

Features:
- Export dashboards to shareable files
- Import dashboards to any datastore
- Version compatibility
- Data snapshot inclusion
"""

from __future__ import annotations

import io
import json
import logging
import os
import tempfile
import zipfile
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, BinaryIO
from uuid import uuid4

import pandas as pd

from .dashboard_generator import DashboardConfig, WidgetConfig
from .measure_engine import DAXMeasure

logger = logging.getLogger(__name__)


# File format version
DBIA_VERSION = "1.0"
DBIA_EXTENSION = ".dbia"
DBIA_MIME_TYPE = "application/x-dbia"


class DashboardFile:
    """
    Represents a portable dashboard file (.dbia format).
    
    Similar to Power BI's .pbix, this contains:
    - Dashboard configuration (layout, widgets)
    - Data model (relationships, measures)
    - Optional cached data
    - Theme settings
    
    Usage:
        # Create from DashboardConfig
        file = DashboardFile.from_config(dashboard_config)
        
        # Save to disk
        file.save("/path/to/dashboard.dbia")
        
        # Load from disk
        file = DashboardFile.load("/path/to/dashboard.dbia")
        
        # Export to bytes for HTTP response
        bytes_data = file.to_bytes()
    """
    
    def __init__(
        self,
        config: DashboardConfig,
        data_model: Optional[Dict[str, Any]] = None,
        cached_data: Optional[Dict[str, pd.DataFrame]] = None,
        theme: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize dashboard file.
        
        Args:
            config: Dashboard configuration
            data_model: Data model with relationships and measures
            cached_data: Optional cached table data
            theme: Visual theme settings
            metadata: Additional metadata
        """
        self.config = config
        self.data_model = data_model or self._build_data_model()
        self.cached_data = cached_data or {}
        self.theme = theme or self._default_theme()
        self.metadata = metadata or self._build_metadata()
    
    @classmethod
    def from_config(
        cls, 
        config: DashboardConfig,
        include_data: bool = False,
        cache_engine = None
    ) -> 'DashboardFile':
        """
        Create a dashboard file from a config.
        
        Args:
            config: Dashboard configuration
            include_data: Whether to include cached data snapshot
            cache_engine: Cache engine for getting cached data
        
        Returns:
            DashboardFile instance
        """
        cached_data = {}
        
        if include_data and cache_engine:
            # Get unique tables referenced by widgets
            tables = set()
            for widget in config.widgets:
                if widget.table:
                    tables.add(widget.table)
            
            # Get cached data for each table
            for table in tables:
                df = cache_engine.get_cached_table(config.datastore_id, table)
                if df is not None:
                    cached_data[table] = df
        
        return cls(
            config=config,
            cached_data=cached_data
        )
    
    def _build_data_model(self) -> Dict[str, Any]:
        """Build data model from config."""
        return {
            'version': DBIA_VERSION,
            'measures': [m.to_dict() for m in self.config.measures],
            'relationships': self.config.relationships,
            'tables': self._get_table_refs(),
        }
    
    def _get_table_refs(self) -> List[Dict[str, str]]:
        """Get table references from widgets."""
        tables = {}
        for widget in self.config.widgets:
            if widget.table and widget.table not in tables:
                tables[widget.table] = {
                    'name': widget.table,
                    'columns': []  # Could be populated from schema
                }
        return list(tables.values())
    
    def _default_theme(self) -> Dict[str, Any]:
        """Default visual theme."""
        return {
            'name': 'default',
            'colors': {
                'primary': '#6366f1',
                'secondary': '#8b5cf6',
                'success': '#10b981',
                'warning': '#f59e0b',
                'danger': '#ef4444',
                'chart_palette': [
                    '#6366f1', '#8b5cf6', '#ec4899', '#f43f5e',
                    '#f97316', '#eab308', '#22c55e', '#14b8a6'
                ]
            },
            'fonts': {
                'heading': 'Inter',
                'body': 'Inter',
            },
            'dark_mode': True,
            'glassmorphism': True,
        }
    
    def _build_metadata(self) -> Dict[str, Any]:
        """Build file metadata."""
        return {
            'format_version': DBIA_VERSION,
            'created_at': datetime.now().isoformat(),
            'created_by': 'Database Insight Assistant',
            'file_type': 'dashboard',
            'includes_data': bool(self.cached_data),
            'widget_count': len(self.config.widgets),
            'measure_count': len(self.config.measures),
        }
    
    # ==========================================================================
    # SERIALIZATION
    # ==========================================================================
    
    def to_bytes(self) -> bytes:
        """
        Serialize dashboard to bytes (ZIP format).
        
        Returns:
            Bytes that can be saved to file or sent via HTTP
        """
        buffer = io.BytesIO()
        
        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
            # Dashboard configuration
            zf.writestr(
                'dashboard.json',
                json.dumps(self.config.to_dict(), indent=2)
            )
            
            # Data model
            zf.writestr(
                'data_model.json',
                json.dumps(self.data_model, indent=2)
            )
            
            # Theme
            zf.writestr(
                'theme.json',
                json.dumps(self.theme, indent=2)
            )
            
            # Metadata
            zf.writestr(
                'metadata.json',
                json.dumps(self.metadata, indent=2)
            )
            
            # Cached data (as JSON for simplicity)
            if self.cached_data:
                for table_name, df in self.cached_data.items():
                    # Convert to JSON (limited to 10000 rows)
                    data_json = df.head(10000).to_json(orient='records')
                    zf.writestr(f'cache/{table_name}.json', data_json)
        
        return buffer.getvalue()
    
    def save(self, path: str) -> str:
        """
        Save dashboard to file.
        
        Args:
            path: File path (extension added if missing)
        
        Returns:
            Actual file path used
        """
        if not path.endswith(DBIA_EXTENSION):
            path += DBIA_EXTENSION
        
        with open(path, 'wb') as f:
            f.write(self.to_bytes())
        
        logger.info(f"Saved dashboard to: {path}")
        return path
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'DashboardFile':
        """
        Load dashboard from bytes.
        
        Args:
            data: ZIP file bytes
        
        Returns:
            DashboardFile instance
        """
        buffer = io.BytesIO(data)
        
        with zipfile.ZipFile(buffer, 'r') as zf:
            # Read dashboard config
            config_data = json.loads(zf.read('dashboard.json'))
            config = cls._parse_config(config_data)
            
            # Read data model
            data_model = json.loads(zf.read('data_model.json'))
            
            # Read theme
            theme = json.loads(zf.read('theme.json'))
            
            # Read metadata
            metadata = json.loads(zf.read('metadata.json'))
            
            # Read cached data
            cached_data = {}
            for name in zf.namelist():
                if name.startswith('cache/') and name.endswith('.json'):
                    table_name = name[6:-5]  # Remove 'cache/' and '.json'
                    data_json = zf.read(name)
                    cached_data[table_name] = pd.read_json(io.BytesIO(data_json))
        
        return cls(
            config=config,
            data_model=data_model,
            cached_data=cached_data,
            theme=theme,
            metadata=metadata
        )
    
    @classmethod
    def load(cls, path: str) -> 'DashboardFile':
        """
        Load dashboard from file.
        
        Args:
            path: File path
        
        Returns:
            DashboardFile instance
        """
        with open(path, 'rb') as f:
            data = f.read()
        
        return cls.from_bytes(data)
    
    @classmethod
    def _parse_config(cls, data: Dict) -> DashboardConfig:
        """Parse config dict into DashboardConfig."""
        widgets = [
            WidgetConfig(
                id=w.get('id', str(uuid4())),
                title=w.get('title', 'Widget'),
                type=w.get('type', 'bar'),
                table=w.get('table', ''),
                x_column=w.get('x_column'),
                y_column=w.get('y_column'),
                aggregation=w.get('aggregation', 'sum'),
                sql=w.get('sql'),
                measure=w.get('measure'),
                x=w.get('x', 0),
                y=w.get('y', 0),
                w=w.get('w', 6),
                h=w.get('h', 4),
                color=w.get('color'),
                format_string=w.get('format_string', '#,##0.00'),
                description=w.get('description', ''),
            )
            for w in data.get('widgets', [])
        ]
        
        measures = [
            DAXMeasure.from_dict(m)
            for m in data.get('measures', [])
        ]
        
        return DashboardConfig(
            id=data.get('id', str(uuid4())),
            name=data.get('name', 'Imported Dashboard'),
            description=data.get('description', ''),
            datastore_id=data.get('datastore_id', ''),
            widgets=widgets,
            measures=measures,
            filters=data.get('filters', []),
            relationships=data.get('relationships', []),
            theme=data.get('theme', 'default'),
            refresh_interval=data.get('refresh_interval', 0),
            created_at=data.get('created_at', ''),
            updated_at=data.get('updated_at', ''),
            version=data.get('version', '1.0'),
        )
    
    # ==========================================================================
    # VALIDATION
    # ==========================================================================
    
    def validate(self) -> Tuple[bool, List[str]]:
        """
        Validate dashboard file integrity.
        
        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues = []
        
        # Check required fields
        if not self.config.id:
            issues.append("Missing dashboard ID")
        
        if not self.config.name:
            issues.append("Missing dashboard name")
        
        if not self.config.widgets:
            issues.append("No widgets defined")
        
        # Validate widgets
        for i, widget in enumerate(self.config.widgets):
            if not widget.title:
                issues.append(f"Widget {i}: missing title")
            if not widget.type:
                issues.append(f"Widget {i}: missing type")
            if widget.type not in ['bar', 'line', 'pie', 'doughnut', 'area', 
                                   'scatter', 'stat_card', 'table']:
                issues.append(f"Widget {i}: invalid type '{widget.type}'")
        
        # Validate measures
        for measure in self.config.measures:
            if not measure.name:
                issues.append(f"Measure missing name")
            if not measure.expression:
                issues.append(f"Measure '{measure.name}': missing expression")
        
        return len(issues) == 0, issues


class DashboardExporter:
    """
    Utility class for exporting dashboards in various formats.
    
    Supports:
    - .dbia (native format)
    - PDF (report export)
    - JSON (API/integration)
    - Image (screenshot)
    """
    
    def __init__(self, dashboard_config: DashboardConfig):
        self.config = dashboard_config
    
    def to_dbia(
        self, 
        include_data: bool = False,
        cache_engine = None
    ) -> bytes:
        """Export as .dbia file bytes."""
        file = DashboardFile.from_config(
            self.config,
            include_data=include_data,
            cache_engine=cache_engine
        )
        return file.to_bytes()
    
    def to_json(self, pretty: bool = True) -> str:
        """Export as JSON string."""
        indent = 2 if pretty else None
        return json.dumps(self.config.to_dict(), indent=indent)
    
    def to_dict(self) -> Dict[str, Any]:
        """Export as dictionary."""
        return self.config.to_dict()
    
    def get_share_data(self) -> Dict[str, Any]:
        """
        Get shareable dashboard data.
        
        Returns minimal data needed to render the dashboard in a viewer.
        """
        return {
            'id': self.config.id,
            'name': self.config.name,
            'description': self.config.description,
            'widgets': [w.to_dict() for w in self.config.widgets],
            'theme': self.config.theme,
            'version': self.config.version,
            'shared_at': datetime.now().isoformat(),
        }


class DashboardImporter:
    """
    Utility class for importing dashboards.
    
    Handles:
    - .dbia files
    - JSON configurations
    - Power BI .pbix (future)
    """
    
    def __init__(self, target_datastore_id: str):
        """
        Initialize importer.
        
        Args:
            target_datastore_id: ID of datastore to import into
        """
        self.target_datastore_id = target_datastore_id
    
    def from_dbia(self, file_data: bytes) -> DashboardConfig:
        """
        Import from .dbia file.
        
        Args:
            file_data: File bytes
        
        Returns:
            DashboardConfig configured for target datastore
        """
        dashboard_file = DashboardFile.from_bytes(file_data)
        
        # Update datastore reference
        config = dashboard_file.config
        config.datastore_id = self.target_datastore_id
        config.id = str(uuid4())  # New ID for imported dashboard
        config.updated_at = datetime.now().isoformat()
        
        return config
    
    def from_json(self, json_data: str) -> DashboardConfig:
        """
        Import from JSON string.
        
        Args:
            json_data: JSON string
        
        Returns:
            DashboardConfig
        """
        data = json.loads(json_data)
        return self._parse_config_dict(data)
    
    def from_dict(self, data: Dict[str, Any]) -> DashboardConfig:
        """
        Import from dictionary.
        
        Args:
            data: Configuration dictionary
        
        Returns:
            DashboardConfig
        """
        return self._parse_config_dict(data)
    
    def _parse_config_dict(self, data: Dict) -> DashboardConfig:
        """Parse dictionary into DashboardConfig."""
        return DashboardFile._parse_config({
            **data,
            'datastore_id': self.target_datastore_id,
            'id': str(uuid4()),
            'updated_at': datetime.now().isoformat(),
        })
    
    def validate_compatibility(
        self, 
        config: DashboardConfig,
        target_tables: List[str]
    ) -> Tuple[bool, List[str]]:
        """
        Check if imported dashboard is compatible with target datastore.
        
        Args:
            config: Imported dashboard config
            target_tables: List of tables in target datastore
        
        Returns:
            Tuple of (is_compatible, list of issues)
        """
        issues = []
        
        # Check widget table references
        for widget in config.widgets:
            if widget.table and widget.table not in target_tables:
                issues.append(
                    f"Widget '{widget.title}' references missing table: {widget.table}"
                )
        
        # Check measure table references
        for measure in config.measures:
            # Extract table references from expression
            import re
            table_refs = re.findall(r'(\w+)\[', measure.expression)
            for table in table_refs:
                if table not in target_tables:
                    issues.append(
                        f"Measure '{measure.name}' references missing table: {table}"
                    )
        
        return len(issues) == 0, issues


def get_dashboard_file_info(path: str) -> Dict[str, Any]:
    """
    Get information about a .dbia file without fully loading it.
    
    Args:
        path: File path
    
    Returns:
        File information dictionary
    """
    info = {
        'path': path,
        'size_bytes': os.path.getsize(path),
        'valid': False,
    }
    
    try:
        with zipfile.ZipFile(path, 'r') as zf:
            # Read metadata only
            if 'metadata.json' in zf.namelist():
                metadata = json.loads(zf.read('metadata.json'))
                info['metadata'] = metadata
                info['valid'] = True
            
            # Get dashboard name
            if 'dashboard.json' in zf.namelist():
                dashboard = json.loads(zf.read('dashboard.json'))
                info['name'] = dashboard.get('name', 'Unknown')
                info['description'] = dashboard.get('description', '')
                info['widget_count'] = len(dashboard.get('widgets', []))
            
            info['includes_data'] = any(
                n.startswith('cache/') for n in zf.namelist()
            )
    
    except Exception as e:
        info['error'] = str(e)
    
    return info
