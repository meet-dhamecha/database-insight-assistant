"""
Power BI-like Dashboard API Views.

Provides REST API endpoints for:
- AI-powered dashboard generation from single prompts
- Dashboard file export/import (.dbia format)
- In-memory cache management
- DAX measure evaluation
- Real-time dashboard data
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict

from django.http import HttpResponse
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

# Use absolute imports from the ingest app
from localdbai.ingest.models import DataStore, AnalyticsDashboard
from localdbai.ingest.serializers import AnalyticsDashboardSerializer

logger = logging.getLogger(__name__)


class PowerBIDashboardGenerateView(APIView):
    """
    Generate a complete Power BI-like dashboard from a single prompt.
    
    This is the main entry point for AI dashboard creation. It:
    1. Analyzes the database schema
    2. Identifies relevant tables and columns
    3. Creates appropriate visualizations
    4. Generates DAX-like measures
    5. Designs responsive layout
    6. Optionally caches data for fast queries
    
    POST /api/datastores/{id}/powerbi/generate/
    
    Request:
    {
        "prompt": "Create a sales dashboard showing revenue trends...",
        "widget_count": 6,
        "import_data": true,  // Cache data for fast queries
        "save": true          // Save to database
    }
    
    Response:
    {
        "success": true,
        "dashboard": {
            "id": "uuid",
            "name": "Sales Dashboard",
            "widgets": [...],
            "measures": [...],
            ...
        },
        "cache_status": {...},
        "generation_time_ms": 1234
    }
    """
    
    def post(self, request, *args, **kwargs):
        import time
        start_time = time.time()
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        prompt = request.data.get("prompt", "")
        widget_count = request.data.get("widget_count", 6)
        import_data = request.data.get("import_data", False)
        save_dashboard = request.data.get("save", False)
        
        if not prompt:
            return Response(
                {"error": "prompt is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from . import (
                DashboardGenerator,
                InMemoryCacheEngine,
                get_cache_engine
            )
            
            # Get cache engine
            cache_engine = get_cache_engine()
            
            # Import data if requested
            cache_status = None
            if import_data:
                cache_status = cache_engine.import_datastore(datastore)
            
            # Generate dashboard
            generator = DashboardGenerator(
                datastore,
                cache_engine=cache_engine
            )
            
            dashboard_config = generator.generate(
                prompt,
                widget_count=widget_count,
                use_ai=True
            )
            
            # Save to database if requested
            saved_dashboard = None
            if save_dashboard:
                saved_dashboard = AnalyticsDashboard.objects.create(
                    name=dashboard_config.name,
                    description=dashboard_config.description,
                    datastore=datastore,
                    layout_config=dashboard_config.to_dict(),
                    is_favorite=False
                )
            
            generation_time = (time.time() - start_time) * 1000
            
            response_data = {
                "success": True,
                "dashboard": dashboard_config.to_dict(),
                "generation_time_ms": round(generation_time, 2),
            }
            
            if cache_status:
                response_data["cache_status"] = cache_status
            
            if saved_dashboard:
                response_data["saved_id"] = str(saved_dashboard.id)
            
            logger.info(
                f"Generated Power BI dashboard for {datastore.name}: "
                f"{len(dashboard_config.widgets)} widgets in {generation_time:.0f}ms"
            )
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Dashboard generation failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBIDashboardExportView(APIView):
    """
    Export a dashboard as a .dbia file (similar to .pbix).
    
    GET /api/dashboards/{id}/export/
    
    Query Params:
    - include_data: Include cached data snapshot (default: false)
    
    Returns:
    - .dbia file download
    """
    
    def get(self, request, *args, **kwargs):
        dashboard = generics.get_object_or_404(
            AnalyticsDashboard, 
            id=kwargs["id"]
        )
        
        include_data = request.query_params.get('include_data', 'false').lower() == 'true'
        
        try:
            from . import (
                DashboardFile,
                DashboardExporter,
                get_cache_engine
            )
            from .dashboard_generator import DashboardConfig, WidgetConfig
            from .measure_engine import DAXMeasure
            
            # Convert stored config to DashboardConfig
            layout = dashboard.layout_config or {}
            
            widgets = [
                WidgetConfig(
                    id=w.get('id', ''),
                    title=w.get('title', ''),
                    type=w.get('type', 'bar'),
                    table=w.get('table', ''),
                    x_column=w.get('x_column'),
                    y_column=w.get('y_column'),
                    aggregation=w.get('aggregation', 'sum'),
                    sql=w.get('sql'),
                    w=w.get('w', 6),
                    h=w.get('h', 4),
                )
                for w in layout.get('widgets', [])
            ]
            
            measures = [
                DAXMeasure.from_dict(m)
                for m in layout.get('measures', [])
            ]
            
            config = DashboardConfig(
                id=str(dashboard.id),
                name=dashboard.name,
                description=dashboard.description,
                datastore_id=str(dashboard.datastore_id),
                widgets=widgets,
                measures=measures,
                created_at=dashboard.created_at.isoformat(),
                updated_at=dashboard.updated_at.isoformat(),
            )
            
            # Create file
            cache_engine = get_cache_engine() if include_data else None
            file = DashboardFile.from_config(
                config,
                include_data=include_data,
                cache_engine=cache_engine
            )
            
            # Return as download
            file_bytes = file.to_bytes()
            filename = f"{dashboard.name.replace(' ', '_')}.dbia"
            
            response = HttpResponse(
                file_bytes,
                content_type='application/x-dbia'
            )
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            response['Content-Length'] = len(file_bytes)
            
            return response
            
        except Exception as e:
            logger.exception("Dashboard export failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBIDashboardImportView(APIView):
    """
    Import a dashboard from a .dbia file.
    
    POST /api/datastores/{id}/powerbi/import/
    
    Request:
    - multipart/form-data with 'file' field
    
    Response:
    {
        "success": true,
        "dashboard_id": "uuid",
        "name": "Imported Dashboard",
        "compatibility": {...}
    }
    """
    parser_classes = [MultiPartParser]
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if 'file' not in request.FILES:
            return Response(
                {"error": "No file provided"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        uploaded_file = request.FILES['file']
        
        if not uploaded_file.name.endswith('.dbia'):
            return Response(
                {"error": "Invalid file format. Expected .dbia file"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from . import DashboardImporter
            
            # Read file
            file_data = uploaded_file.read()
            
            # Import
            importer = DashboardImporter(str(datastore.id))
            config = importer.from_dbia(file_data)
            
            # Check compatibility
            table_names = [tp.table_name for tp in datastore.tables.all()]
            is_compatible, issues = importer.validate_compatibility(config, table_names)
            
            # Save to database
            saved = AnalyticsDashboard.objects.create(
                name=config.name,
                description=config.description,
                datastore=datastore,
                layout_config=config.to_dict(),
            )
            
            return Response({
                "success": True,
                "dashboard_id": str(saved.id),
                "name": config.name,
                "widget_count": len(config.widgets),
                "compatibility": {
                    "is_compatible": is_compatible,
                    "issues": issues
                }
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.exception("Dashboard import failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBICacheStatusView(APIView):
    """
    Get VertiPaq-like cache status for a datastore.
    
    GET /api/datastores/{id}/powerbi/cache/
    
    Response:
    {
        "mode": "import",  // or "direct"
        "cached_tables": [...],
        "total_rows": 100000,
        "memory_mb": 50.5,
        "last_refresh": "2024-01-01T00:00:00"
    }
    """
    
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        try:
            from . import get_cache_engine
            
            cache_engine = get_cache_engine()
            cache_status = cache_engine.get_cache_status(str(datastore.id))
            
            cache_status['datastore_name'] = datastore.name
            cache_status['mode'] = 'import' if cache_status['total_cached_tables'] > 0 else 'direct'
            
            return Response(cache_status, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Cache status check failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBICacheImportView(APIView):
    """
    Import data into VertiPaq-like cache (Import Mode).
    
    POST /api/datastores/{id}/powerbi/cache/import/
    
    Request:
    {
        "tables": ["orders", "customers"],  // Optional, imports all if not specified
        "row_limit": 100000
    }
    
    Response:
    {
        "success": true,
        "tables_imported": 5,
        "total_rows": 50000,
        "compression_ratio": 5.2
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        tables = request.data.get("tables")
        row_limit = request.data.get("row_limit")
        
        try:
            from . import get_cache_engine
            
            cache_engine = get_cache_engine()
            result = cache_engine.import_datastore(
                datastore,
                tables=tables,
                row_limit=row_limit
            )
            
            return Response({
                "success": True,
                **result
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Cache import failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBICacheInvalidateView(APIView):
    """
    Invalidate cache for a datastore (like Power BI Refresh).
    
    POST /api/datastores/{id}/powerbi/cache/invalidate/
    
    Request:
    {
        "table": "orders"  // Optional, invalidates all if not specified
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        table_name = request.data.get("table")
        
        try:
            from . import get_cache_engine
            
            cache_engine = get_cache_engine()
            deleted_count = cache_engine.invalidate_table_cache(
                str(datastore.id),
                table_name
            )
            
            return Response({
                "success": True,
                "invalidated_entries": deleted_count,
                "table": table_name or "all"
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Cache invalidation failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBIMeasureEvaluateView(APIView):
    """
    Evaluate a DAX-like measure.
    
    POST /api/datastores/{id}/powerbi/measure/
    
    Request:
    {
        "expression": "SUM(Sales[Amount])",
        "filters": {"Region": "West"}
    }
    
    Response:
    {
        "value": 12345.67,
        "formatted": "$12,345.67"
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        expression = request.data.get("expression", "")
        filters = request.data.get("filters", {})
        
        if not expression:
            return Response(
                {"error": "expression is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from . import MeasureEngine, get_cache_engine
            
            measure_engine = MeasureEngine(get_cache_engine())
            value = measure_engine.evaluate(
                str(datastore.id),
                expression,
                filter_context=filters
            )
            
            # Format value
            formatted = f"{value:,.2f}" if isinstance(value, (int, float)) else str(value)
            
            return Response({
                "expression": expression,
                "value": value,
                "formatted": formatted,
                "filters_applied": bool(filters)
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Measure evaluation failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBITimeIntelligenceView(APIView):
    """
    Calculate time intelligence (YoY, MoM, YTD, etc.).
    
    POST /api/datastores/{id}/powerbi/time-intelligence/
    
    Request:
    {
        "table": "sales",
        "value_column": "amount",
        "date_column": "order_date",
        "calculation": "YOY"  // YOY, MOM, YTD, MTD, RUNNING_TOTAL
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        table = request.data.get("table")
        value_column = request.data.get("value_column")
        date_column = request.data.get("date_column")
        calculation = request.data.get("calculation", "YOY")
        filters = request.data.get("filters", {})
        
        if not all([table, value_column, date_column]):
            return Response(
                {"error": "table, value_column, and date_column are required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from . import MeasureEngine, get_cache_engine
            
            measure_engine = MeasureEngine(get_cache_engine())
            result = measure_engine.calculate_time_intelligence(
                str(datastore.id),
                table,
                value_column,
                date_column,
                calculation,
                filter_context=filters
            )
            
            # Convert DataFrame to records
            if hasattr(result, 'to_dict'):
                data = result.to_dict('records')
            else:
                data = []
            
            return Response({
                "calculation": calculation,
                "table": table,
                "data": data,
                "row_count": len(data)
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Time intelligence calculation failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBIDashboardDataView(APIView):
    """
    Get real-time data for all widgets in a dashboard.
    
    Uses cached data when available (Import Mode) for fast responses.
    
    GET /api/dashboards/{id}/data/
    
    Query Params:
    - filters: URL-encoded JSON of global filters
    
    Response:
    {
        "widgets": {
            "widget_1": {"labels": [...], "datasets": [...]},
            "widget_2": {"value": 12345, "formatted": "$12,345"},
            ...
        },
        "execution_time_ms": 45
    }
    """
    
    def get(self, request, *args, **kwargs):
        import time
        start_time = time.time()
        
        dashboard = generics.get_object_or_404(
            AnalyticsDashboard,
            id=kwargs["id"]
        )
        
        # Parse global filters
        filters_param = request.query_params.get('filters', '{}')
        try:
            global_filters = json.loads(filters_param)
        except json.JSONDecodeError:
            global_filters = {}
        
        try:
            from . import MeasureEngine, get_cache_engine
            
            cache_engine = get_cache_engine()
            measure_engine = MeasureEngine(cache_engine)
            
            layout = dashboard.layout_config or {}
            widgets_data = {}
            
            for widget in layout.get('widgets', []):
                widget_id = widget.get('id', '')
                
                try:
                    data = measure_engine.calculate_widget_data(
                        str(dashboard.datastore_id),
                        widget,
                        filter_context=global_filters
                    )
                    widgets_data[widget_id] = data
                except Exception as e:
                    logger.warning(f"Widget {widget_id} data failed: {e}")
                    widgets_data[widget_id] = {"error": str(e)}
            
            execution_time = (time.time() - start_time) * 1000
            
            return Response({
                "dashboard_id": str(dashboard.id),
                "widgets": widgets_data,
                "execution_time_ms": round(execution_time, 2),
                "data_source": "cache" if cache_engine.get_cache_status(
                    str(dashboard.datastore_id)
                )['total_cached_tables'] > 0 else "direct"
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Dashboard data fetch failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PowerBISuggestVisualizationsView(APIView):
    """
    Get AI-powered visualization suggestions for a table.
    
    GET /api/datastores/{id}/powerbi/suggest/{table_name}/
    
    Response:
    {
        "table": "sales",
        "suggestions": [
            {
                "type": "line",
                "title": "Amount Over Time",
                "x_column": "date",
                "y_column": "amount",
                "reason": "Time series data detected"
            },
            ...
        ]
    }
    """
    
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        table_name = kwargs.get("table_name")
        
        if not table_name:
            return Response(
                {"error": "table_name is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from . import DashboardGenerator
            
            generator = DashboardGenerator(datastore)
            suggestions = generator.suggest_visualizations(table_name)
            
            return Response({
                "table": table_name,
                "suggestions": suggestions
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Visualization suggestion failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
