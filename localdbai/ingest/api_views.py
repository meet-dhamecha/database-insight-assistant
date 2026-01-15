"""
API Views for Data Modeling & Relationship Management.

Provides endpoints for:
- Relationship detection (AI-powered with multi-LLM)
- CRUD operations for relationships
- Role-playing dimension management
- Cross-filter direction control
- Visual diagram data (D3.js compatible)
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from localdbai.ingest.models import DataStore, TableProfile

logger = logging.getLogger(__name__)


class DataModelAnalyzeView(APIView):
    """
    POST /api/datastores/{id}/data-model/analyze/
    
    Analyzes schema and detects relationships using AI-powered multi-LLM.
    
    Request body:
    {
        "use_ai": true  // Optional, default true
    }
    """
      
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        use_ai = request.data.get("use_ai", True)
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            # Get datastore and tables
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Build table schema from TableProfile
            tables = []
            for table_profile in datastore.tables.all():
                columns = []
                col_details = table_profile.column_details or []
                
                for col in col_details:
                    if isinstance(col, dict):
                        columns.append({
                            "name": col.get("name", ""),
                            "type": col.get("type", col.get("dtype", "unknown")),
                            "is_primary_key": col.get("is_primary_key", False),
                            "is_foreign_key": col.get("is_foreign_key", False),
                            "is_unique": col.get("is_unique", False),   
                        })
                    else:
                        columns.append({
                            "name": str(col),
                            "type": "unknown",  
                        })
                
                tables.append({
                    "name": table_profile.table_name,
                    "columns": columns,
                    "row_count": table_profile.row_count,
                })
            
            # Analyze with the engine
            engine = get_data_modeling_engine(str(datastore_id))
            result = engine.analyze_schema(tables, use_ai=use_ai)
            
            # Store relationships in datastore metadata
            if not datastore.metadata:
                datastore.metadata = {}
            datastore.metadata["relationships"] = result["relationships"]
            datastore.save(update_fields=["metadata"])
            
            return Response({
                "success": True,
                "datastore_id": str(datastore_id),
                "datastore_name": datastore.name,
                **result,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Schema analysis failed")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataModelRelationshipsView(APIView):
    """
    GET /api/datastores/{id}/data-model/relationships/
    POST /api/datastores/{id}/data-model/relationships/
    
    List or create relationships.
    """
    
    def get(self, request, *args, **kwargs):
        """Get all relationships for a datastore."""
        datastore_id = kwargs.get("id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Load relationships from metadata
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            # Separate active and inactive
            all_rels = engine.get_all_relationships()
            active = [r for r in all_rels if r.get("is_active", True)]
            inactive = [r for r in all_rels if not r.get("is_active", True)]
            
            return Response({
                "success": True,
                "relationships": all_rels,
                "active_count": len(active),
                "inactive_count": len(inactive),
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to get relationships")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def post(self, request, *args, **kwargs):
        """Create a new relationship."""
        datastore_id = kwargs.get("id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Load existing relationships
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            # Create new relationship
            result = engine.create_relationship(request.data)
            
            if result.get("success"):
                # Save back to metadata
                if not datastore.metadata:
                    datastore.metadata = {}
                datastore.metadata["relationships"] = engine.get_all_relationships()
                datastore.save(update_fields=["metadata"])
            
            return Response(result)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to create relationship")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataModelRelationshipDetailView(APIView):
    """
    GET /api/datastores/{id}/data-model/relationships/{rel_id}/
    PUT /api/datastores/{id}/data-model/relationships/{rel_id}/
    DELETE /api/datastores/{id}/data-model/relationships/{rel_id}/
    
    CRUD operations for a specific relationship.
    """
    
    def get(self, request, *args, **kwargs):
        """Get a specific relationship."""
        datastore_id = kwargs.get("id")
        rel_id = kwargs.get("rel_id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            rel = engine.manager.get_relationship(rel_id)
            if not rel:
                return Response({
                    "success": False,
                    "error": "Relationship not found",
                }, status=status.HTTP_404_NOT_FOUND)
            
            return Response({
                "success": True,
                "relationship": rel.to_dict(),
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to get relationship")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def put(self, request, *args, **kwargs):
        """Update a relationship."""
        datastore_id = kwargs.get("id")
        rel_id = kwargs.get("rel_id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            result = engine.update_relationship(rel_id, request.data)
            
            if result.get("success"):
                if not datastore.metadata:
                    datastore.metadata = {}
                datastore.metadata["relationships"] = engine.get_all_relationships()
                datastore.save(update_fields=["metadata"])
            
            return Response(result)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to update relationship")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def delete(self, request, *args, **kwargs):
        """Delete a relationship."""
        datastore_id = kwargs.get("id")
        rel_id = kwargs.get("rel_id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            result = engine.delete_relationship(rel_id)
            
            if result.get("success"):
                if not datastore.metadata:
                    datastore.metadata = {}
                datastore.metadata["relationships"] = engine.get_all_relationships()
                datastore.save(update_fields=["metadata"])
            
            return Response(result)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to delete relationship")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataModelToggleRelationshipView(APIView):
    """
    POST /api/datastores/{id}/data-model/relationships/{rel_id}/toggle/
    
    Toggle a relationship's active/inactive status.
    Used for role-playing dimensions.
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        rel_id = kwargs.get("rel_id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            rel = engine.manager.toggle_relationship_active(rel_id)
            
            if rel:
                if not datastore.metadata:
                    datastore.metadata = {}
                datastore.metadata["relationships"] = engine.get_all_relationships()
                datastore.save(update_fields=["metadata"])
                
                return Response({
                    "success": True,
                    "relationship": rel.to_dict(),
                    "message": f"Relationship is now {'active' if rel.is_active else 'inactive'}",
                })
            else:
                return Response({
                    "success": False,
                    "error": "Relationship not found",
                }, status=status.HTTP_404_NOT_FOUND)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to toggle relationship")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataModelDiagramView(APIView):
    """
    GET /api/datastores/{id}/data-model/diagram/
    
    Returns D3.js-compatible diagram data for visual rendering.
    """
    
    def get(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Build tables data
            tables = []
            for table_profile in datastore.tables.all():
                columns = []
                col_details = table_profile.column_details or []
                
                for col in col_details:
                    if isinstance(col, dict):
                        columns.append({
                            "name": col.get("name", ""),
                            "type": col.get("type", col.get("dtype", "unknown")),
                            "is_primary_key": col.get("is_primary_key", False),
                            "is_foreign_key": col.get("is_foreign_key", False),
                        })
                    else:
                        columns.append({
                            "name": str(col),
                            "type": "unknown",
                        })
                
                tables.append({
                    "name": table_profile.table_name,
                    "columns": columns,
                    "row_count": table_profile.row_count,
                })
            
            # Load relationships and generate diagram
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            diagram = engine.get_diagram_data(tables)
            
            return Response({
                "success": True,
                "datastore_id": str(datastore_id),
                "datastore_name": datastore.name,
                **diagram,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to get diagram data")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataModelUseRelationshipDAXView(APIView):
    """
    POST /api/datastores/{id}/data-model/userelationship/
    
    Generate DAX code with USERELATIONSHIP for an inactive relationship.
    
    Request body:
    {
        "relationship_id": "rel_123",
        "measure_expression": "SUM(Sales[Amount])"
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        rel_id = request.data.get("relationship_id", "")
        measure_expression = request.data.get("measure_expression", "")
        
        if not rel_id or not measure_expression:
            return Response({
                "success": False,
                "error": "relationship_id and measure_expression are required",
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            from .relationship_engine import get_data_modeling_engine
            
            datastore = DataStore.objects.get(id=datastore_id)
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            dax_code = engine.generate_userelationship_dax(rel_id, measure_expression)
            
            return Response({
                "success": True,
                "dax_code": dax_code,
                "original_expression": measure_expression,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to generate USERELATIONSHIP DAX")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataModelCrossFilterView(APIView):
    """
    PUT /api/datastores/{id}/data-model/relationships/{rel_id}/cross-filter/
    
    Set the cross-filter direction for a relationship.
    
    Request body:
    {
        "direction": "single" | "both"
    }
    """
    
    def put(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        rel_id = kwargs.get("rel_id")
        direction = request.data.get("direction", "single")
        
        if direction not in ["single", "both"]:
            return Response({
                "success": False,
                "error": "direction must be 'single' or 'both'",
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            from .relationship_engine import get_data_modeling_engine, CrossFilterDirection
            
            datastore = DataStore.objects.get(id=datastore_id)
            relationships_data = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            engine = get_data_modeling_engine(str(datastore_id))
            engine.load_relationships(relationships_data)
            
            rel = engine.manager.set_cross_filter_direction(
                rel_id,
                CrossFilterDirection(direction)
            )
            
            if rel:
                if not datastore.metadata:
                    datastore.metadata = {}
                datastore.metadata["relationships"] = engine.get_all_relationships()
                datastore.save(update_fields=["metadata"])
                
                return Response({
                    "success": True,
                    "relationship": rel.to_dict(),
                    "message": f"Cross-filter direction set to '{direction}'",
                })
            else:
                return Response({
                    "success": False,
                    "error": "Relationship not found",
                }, status=status.HTTP_404_NOT_FOUND)
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to set cross-filter direction")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TableClassifyView(APIView):
    """
    POST /api/datastores/{id}/data-model/tables/{table_name}/classify/
    
    Classify a specific table.
    
    Request body (optional):
    {
        "use_ai": true  // Whether to use AI for classification
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        table_name = kwargs.get("table_name")
        use_ai = request.data.get("use_ai", True)
        
        try:
            from .table_classifier import TableClassifier
            
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Find the table profile
            try:
                table_profile = TableProfile.objects.get(
                    datastore=datastore,
                    table_name=table_name
                )
            except TableProfile.DoesNotExist:
                return Response({
                    "success": False,
                    "error": f"Table '{table_name}' not found",
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Get column info
            columns = []
            col_details = table_profile.column_details or []
            for col in col_details:
                if isinstance(col, dict):
                    columns.append({
                        "name": col.get("name", ""),
                        "data_type": col.get("type", col.get("dtype", "unknown")),
                        "is_primary_key": col.get("is_primary_key", False),
                        "is_nullable": col.get("nullable", True),
                    })
            
            # Get existing relationships for context
            relationships = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            # Classify the table
            classifier = TableClassifier(str(datastore_id))
            result = classifier.classify(
                table_name=table_name,
                columns=columns,
                row_count=table_profile.row_count,
                relationships=relationships,
                use_ai=use_ai
            )
            
            return Response({
                "success": True,
                "table_name": table_name,
                "classification": result.classification,
                "confidence": result.confidence,
                "method": result.method,
                "reasoning": result.reasoning,
                "alternatives": [
                    {"classification": c, "confidence": conf}
                    for c, conf in result.alternative_classifications
                ],
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to classify table")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TableClassifyAllView(APIView):
    """
    POST /api/datastores/{id}/data-model/tables/classify-all/
    
    Classify all tables in a datastore.
    
    Request body (optional):
    {
        "use_ai": true
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore_id = kwargs.get("id")
        use_ai = request.data.get("use_ai", True)
        
        try:
            from .table_classifier import TableClassifier
            from localdbai.ingest.models import TableMetadata, TableClassification
            
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Build tables list
            tables = []
            for table_profile in datastore.tables.all():
                columns = []
                col_details = table_profile.column_details or []
                for col in col_details:
                    if isinstance(col, dict):
                        columns.append({
                            "name": col.get("name", ""),
                            "data_type": col.get("type", col.get("dtype", "unknown")),
                            "is_primary_key": col.get("is_primary_key", False),
                            "is_nullable": col.get("nullable", True),
                        })
                
                tables.append({
                    "name": table_profile.table_name,
                    "columns": columns,
                    "row_count": table_profile.row_count,
                    "profile": table_profile,
                })
            
            # Get relationships
            relationships = datastore.metadata.get("relationships", []) if datastore.metadata else []
            
            # Classify all tables
            classifier = TableClassifier(str(datastore_id))
            results = classifier.classify_all(
                tables=[{k: v for k, v in t.items() if k != 'profile'} for t in tables],
                relationships=relationships,
                use_ai=use_ai
            )
            
            # Store classifications in TableMetadata
            classifications_stored = 0
            for table_data in tables:
                table_name = table_data["name"]
                table_profile = table_data["profile"]
                
                if table_name in results:
                    result = results[table_name]
                    
                    # Create or update TableMetadata
                    metadata, created = TableMetadata.objects.get_or_create(
                        table_profile=table_profile,
                        defaults={
                            "classification": result.classification,
                            "classification_confidence": result.confidence,
                            "classification_method": result.method,
                        }
                    )
                    
                    if not created:
                        metadata.classification = result.classification
                        metadata.classification_confidence = result.confidence
                        metadata.classification_method = result.method
                        metadata.save(update_fields=[
                            "classification", "classification_confidence", "classification_method"
                        ])
                    
                    classifications_stored += 1
            
            # Prepare response
            classification_summary = {}
            for table_name, result in results.items():
                classification_summary[table_name] = {
                    "classification": result.classification,
                    "confidence": result.confidence,
                    "method": result.method,
                    "reasoning": result.reasoning,
                }
            
            return Response({
                "success": True,
                "datastore_id": str(datastore_id),
                "total_tables": len(tables),
                "classifications_stored": classifications_stored,
                "classifications": classification_summary,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to classify tables")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TableMetadataView(APIView):
    """
    GET/PUT /api/datastores/{id}/data-model/tables/{table_name}/metadata/
    
    Get or update table metadata including classification, business description, etc.
    """
    
    def get(self, request, *args, **kwargs):
        """Get table metadata."""
        datastore_id = kwargs.get("id")
        table_name = kwargs.get("table_name")
        
        try:
            from localdbai.ingest.models import TableMetadata
            
            datastore = DataStore.objects.get(id=datastore_id)
            table_profile = TableProfile.objects.get(
                datastore=datastore,
                table_name=table_name
            )
            
            try:
                metadata = table_profile.extended_metadata
                return Response({
                    "success": True,
                    "table_name": table_name,
                    "metadata": {
                        "classification": metadata.classification,
                        "classification_confidence": metadata.classification_confidence,
                        "classification_method": metadata.classification_method,
                        "business_description": metadata.business_description,
                        "technical_description": metadata.technical_description,
                        "data_owner": metadata.data_owner,
                        "data_steward": metadata.data_steward,
                        "owning_team": metadata.owning_team,
                        "source_system": metadata.source_system,
                        "refresh_frequency": metadata.refresh_frequency,
                        "data_sensitivity": metadata.data_sensitivity,
                        "tags": metadata.tags,
                        "glossary_terms": metadata.glossary_terms,
                    }
                })
            except TableMetadata.DoesNotExist:
                return Response({
                    "success": True,
                    "table_name": table_name,
                    "metadata": None,
                    "message": "No metadata exists for this table",
                })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except TableProfile.DoesNotExist:
            return Response({
                "success": False,
                "error": f"Table '{table_name}' not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to get table metadata")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def put(self, request, *args, **kwargs):
        """Update table metadata."""
        datastore_id = kwargs.get("id")
        table_name = kwargs.get("table_name")
        
        try:
            from localdbai.ingest.models import TableMetadata
            
            datastore = DataStore.objects.get(id=datastore_id)
            table_profile = TableProfile.objects.get(
                datastore=datastore,
                table_name=table_name
            )
            
            # Get or create metadata
            metadata, created = TableMetadata.objects.get_or_create(
                table_profile=table_profile
            )
            
            # Update fields
            updatable_fields = [
                'classification', 'business_description', 'technical_description',
                'data_owner', 'data_steward', 'owning_team', 'source_system',
                'refresh_frequency', 'data_sensitivity', 'tags', 'glossary_terms',
                'scd_effective_date_column', 'scd_end_date_column', 'scd_current_flag_column',
            ]
            
            updated_fields = []
            for field in updatable_fields:
                if field in request.data:
                    setattr(metadata, field, request.data[field])
                    updated_fields.append(field)
            
            if 'classification' in request.data:
                metadata.classification_method = 'manual'
                metadata.classification_confidence = 1.0
                updated_fields.extend(['classification_method', 'classification_confidence'])
            
            if updated_fields:
                updated_fields.append('updated_at')
                metadata.save(update_fields=updated_fields)
            
            return Response({
                "success": True,
                "table_name": table_name,
                "updated_fields": updated_fields,
                "created": created,
            })
            
        except DataStore.DoesNotExist:
            return Response({
                "success": False,
                "error": "DataStore not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except TableProfile.DoesNotExist:
            return Response({
                "success": False,
                "error": f"Table '{table_name}' not found",
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.exception("Failed to update table metadata")
            return Response({
                "success": False,
                "error": str(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

