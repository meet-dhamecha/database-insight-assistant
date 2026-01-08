"""
API Views for Advanced DAX Formula Builder.

Provides endpoints for:
- Formula validation
- AI-powered formula generation (multi-LLM)
- Measure templates
- Function reference
- Autocomplete suggestions
- Time intelligence wizard
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from localdbai.ingest.models import DataStore, TableProfile

logger = logging.getLogger(__name__)


class AdvancedDAXFunctionsView(APIView):
    """
    GET /api/dax/functions/
    GET /api/dax/functions/?category=time_intelligence
    
    Returns all available DAX functions with descriptions and syntax.
    """
    
    def get(self, request, *args, **kwargs):
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            engine = get_advanced_dax_engine()
            category = request.query_params.get("category", None)
            
            functions = engine.get_functions(category=category)
            
            # Group by category
            grouped = {}
            for func in functions:
                cat = func["category"]
                if cat not in grouped:
                    grouped[cat] = []
                grouped[cat].append(func)
            
            return Response({
                "success": True,
                "functions": functions,
                "grouped": grouped,
                "categories": list(grouped.keys()),
                "total_count": len(functions),
            })
            
        except Exception as e:
            logger.exception("Failed to get DAX functions")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXTemplatesView(APIView):
    """
    GET /api/dax/templates/
    GET /api/dax/templates/?category=Time%20Intelligence
    
    Returns pre-built measure templates.
    """
    
    def get(self, request, *args, **kwargs):
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            engine = get_advanced_dax_engine()
            category = request.query_params.get("category", None)
            
            templates = engine.get_templates(category=category)
            
            # Get unique categories
            categories = list(set(t["category"] for t in templates))
            
            return Response({
                "success": True,
                "templates": templates,
                "categories": categories,
                "total_count": len(templates),
            })
            
        except Exception as e:
            logger.exception("Failed to get DAX templates")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXValidateView(APIView):
    """
    POST /api/datastores/{id}/dax/validate/
    
    Validates a DAX formula and returns detailed error information.
    
    Request body:
    {
        "formula": "SUM(Sales[Amount])"
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        formula = request.data.get("formula", "")
        
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            # Get datastore schema
            datastore = DataStore.objects.get(id=datastore_id)
            tables = list(datastore.tables.values_list("table_name", flat=True))
            
            # Get columns for each table
            table_columns = {}
            for table_profile in datastore.tables.all():
                columns = table_profile.column_details or []
                if isinstance(columns, list):
                    table_columns[table_profile.table_name] = [
                        col.get("name", col) if isinstance(col, dict) else col
                        for col in columns
                    ]
            
            # Initialize engine with schema
            engine = get_advanced_dax_engine()
            engine.set_schema(tables, table_columns)
            
            # Validate
            result = engine.validate_formula(formula)
            
            return Response({
                "success": True,
                "validation": result,
                "formula": formula,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Formula validation failed")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXGenerateView(APIView):
    """
    POST /api/datastores/{id}/dax/generate/
    
    Generates a DAX formula from natural language description using multi-LLM.
    
    Request body:
    {
        "description": "Calculate year over year growth for sales",
        "provider": "gemini"  // Optional: force specific LLM
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        description = request.data.get("description", "")
        preferred_provider = request.data.get("provider", None)
        
        if not description:
            return Response({
                "success": False,
                "error": "Description is required",
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            # Get datastore schema
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Build table schema
            table_schema = {}
            for table_profile in datastore.tables.all():
                columns = table_profile.column_details or []
                if isinstance(columns, list):
                    table_schema[table_profile.table_name] = [
                        col if isinstance(col, dict) else {"name": col, "type": "unknown"}
                        for col in columns
                    ]
            
            # Get existing measures (from dashboard configs if available)
            existing_measures = []
            
            engine = get_advanced_dax_engine()
            result = engine.generate_formula(
                description=description,
                table_schema=table_schema,
                existing_measures=existing_measures,
                provider=preferred_provider,
            )
            
            return Response(result)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Formula generation failed")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXAutocompleteView(APIView):
    """
    POST /api/datastores/{id}/dax/autocomplete/
    
    Get autocomplete suggestions for a partial formula.
    
    Request body:
    {
        "formula": "SUM(Sales[",
        "cursor_position": 10
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        formula = request.data.get("formula", "")
        cursor_position = request.data.get("cursor_position", len(formula))
        
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            # Get datastore schema
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Build table schema
            table_schema = {}
            for table_profile in datastore.tables.all():
                columns = table_profile.column_details or []
                if isinstance(columns, list):
                    table_schema[table_profile.table_name] = [
                        col if isinstance(col, dict) else {"name": col, "type": "unknown"}
                        for col in columns
                    ]
            
            engine = get_advanced_dax_engine()
            suggestions = engine.get_autocomplete(
                partial_formula=formula,
                cursor_position=cursor_position,
                table_schema=table_schema,
            )
            
            return Response({
                "success": True,
                "suggestions": suggestions,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Autocomplete failed")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXExecuteView(APIView):
    """
    POST /api/datastores/{id}/dax/execute/
    
    Execute a DAX formula and return results.
    
    Request body:
    {
        "formula": "SUM(Sales[Amount])",
        "filters": {"Region": "West"}  // Optional
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        formula = request.data.get("formula", "")
        filters = request.data.get("filters", None)
        
        if not formula:
            return Response({
                "success": False,
                "error": "Formula is required",
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            # Verify datastore exists
            datastore = DataStore.objects.get(id=datastore_id)
            
            engine = get_advanced_dax_engine()
            result = engine.execute_formula(
                datastore_id=str(datastore_id),
                expression=formula,
                filter_context=filters,
            )
            
            return Response(result)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Formula execution failed")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXTimeIntelligenceWizardView(APIView):
    """
    GET /api/dax/time-intelligence/
    
    Returns the time intelligence wizard configuration with available
    functions, presets, and parameter definitions.
    """
    
    def get(self, request, *args, **kwargs):
        try:
            from .advanced_dax_engine import get_advanced_dax_engine
            
            engine = get_advanced_dax_engine()
            wizard_config = engine.get_time_intelligence_wizard()
            
            return Response({
                "success": True,
                "wizard": wizard_config,
            })
            
        except Exception as e:
            logger.exception("Failed to get time intelligence wizard")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXDataStoreSchemaView(APIView):
    """
    GET /api/datastores/{id}/dax/schema/
    
    Returns the datastore schema formatted for the DAX formula builder.
    """
    
    def get(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        
        try:
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Build schema with type information
            tables = []
            for table_profile in datastore.tables.all():
                columns = []
                col_details = table_profile.column_details or []
                
                for col in col_details:
                    if isinstance(col, dict):
                        col_name = col.get("name", "")
                        col_type = col.get("type", col.get("dtype", "unknown"))
                        is_numeric = col.get("is_numeric", False) or "int" in col_type.lower() or "float" in col_type.lower()
                        is_date = "date" in col_type.lower() or "time" in col_type.lower()
                    else:
                        col_name = str(col)
                        col_type = "unknown"
                        is_numeric = False
                        is_date = False
                    
                    columns.append({
                        "name": col_name,
                        "type": col_type,
                        "is_numeric": is_numeric,
                        "is_date": is_date,
                    })
                
                tables.append({
                    "name": table_profile.table_name,
                    "columns": columns,
                    "row_count": table_profile.row_count,
                })
            
            return Response({
                "success": True,
                "datastore_id": str(datastore_id),
                "datastore_name": datastore.name,
                "tables": tables,
                "table_count": len(tables),
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to get schema")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdvancedDAXLLMProvidersView(APIView):
    """
    GET /api/dax/providers/
    
    Returns available LLM providers and their status for formula generation.
    """
    
    def get(self, request, *args, **kwargs):
        try:
            from localdbai.ingest.services.agents.llm_providers import get_llm_manager, LLMProvider
            
            manager = get_llm_manager()
            available = manager.get_available_providers()
            
            providers = []
            for provider in LLMProvider:
                is_available = provider in available
                providers.append({
                    "name": provider.value,
                    "available": is_available,
                    "description": self._get_provider_description(provider),
                    "recommended_for": self._get_provider_recommendation(provider),
                })
            
            return Response({
                "success": True,
                "providers": providers,
                "default": available[0].value if available else None,
            })
            
        except Exception as e:
            logger.exception("Failed to get providers")
            return Response({
                "success": False,
                "error": str(e),
                "providers": [],
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _get_provider_description(self, provider) -> str:
        descriptions = {
            "gemini": "Google Gemini - Best for complex multi-step formulas",
            "groq": "Groq (Llama 3.3) - Fastest for simple formulas",
            "huggingface": "HuggingFace - DeepSeek model",
            "openrouter": "OpenRouter - Multi-model gateway",
        }
        return descriptions.get(provider.value, "LLM Provider")
    
    def _get_provider_recommendation(self, provider) -> str:
        recommendations = {
            "gemini": "Complex time intelligence, nested CALCULATE, multi-measure formulas",
            "groq": "Simple aggregations (SUM, AVG, COUNT), quick iterations",
            "huggingface": "General purpose formulas",
            "openrouter": "Fallback when other providers are unavailable",
        }
        return recommendations.get(provider.value, "General use")
