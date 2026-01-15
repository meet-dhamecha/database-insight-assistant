from django.urls import path

from . import api_views


urlpatterns = [
    # Health check
    path("health/", api_views.HealthCheckView.as_view(), name="health-check"),
    
    # Datastore CRUD
    path("datastores/", api_views.DataStoreListView.as_view(), name="datastore-list"),
    path(
        "datastores/upload/",
        api_views.DataStoreUploadView.as_view(),
        name="datastore-upload",
    ),
    path(
        "datastores/<uuid:id>/",
        api_views.DataStoreDetailView.as_view(),
        name="datastore-detail",
    ),
    path(
        "datastores/<uuid:id>/download/",
        api_views.DataStoreDownloadView.as_view(),
        name="datastore-download",
    ),
    path(
        "datastores/<uuid:id>/delete/",
        api_views.DataStoreDeleteView.as_view(),
        name="datastore-delete",
    ),
    
    # Online Database Connection
    path(
        "datastores/connect/",
        api_views.DataStoreConnectView.as_view(),
        name="datastore-connect",
    ),
    path(
        "datastores/test-connection/",
        api_views.DataStoreTestConnectionView.as_view(),
        name="datastore-test-connection",
    ),
    path(
        "datastores/<uuid:id>/refresh/",
        api_views.DataStoreRefreshView.as_view(),
        name="datastore-refresh",
    ),
    path(
        "datastores/<uuid:id>/index/",
        api_views.DataStoreIndexView.as_view(),
        name="datastore-index",
    ),
    
    # Queries
    path(
        "datastores/<uuid:id>/query/",
        api_views.DataStoreQueryView.as_view(),
        name="datastore-query",
    ),
    path(
        "datastores/<uuid:id>/execute/",
        api_views.DataStoreExecuteQueryView.as_view(),
        name="datastore-execute",
    ),
    
    # Tables
    path(
        "datastores/<uuid:id>/tables/",
        api_views.DataStoreTableListView.as_view(),
        name="datastore-table-list",
    ),
    path(
        "datastores/<uuid:id>/tables/<str:table_name>/rows/",
        api_views.DataStoreTableRowsView.as_view(),
        name="datastore-table-rows",
    ),
    path(
        "datastores/<uuid:id>/tables/<str:table_name>/schema/",
        api_views.DataStoreTableSchemaView.as_view(),
        name="datastore-table-schema",
    ),
    
    # ==========================================================================
    # FAST CACHE MANAGEMENT (for online databases)
    # ==========================================================================
    path(
        "datastores/<uuid:id>/cache/status/",
        api_views.DataStoreCacheStatusView.as_view(),
        name="datastore-cache-status",
    ),
    path(
        "datastores/<uuid:id>/cache/create-mirror/",
        api_views.DataStoreCreateMirrorView.as_view(),
        name="datastore-create-mirror",
    ),
    path(
        "datastores/<uuid:id>/cache/invalidate/",
        api_views.DataStoreInvalidateCacheView.as_view(),
        name="datastore-invalidate-cache",
    ),
    path(
        "datastores/<uuid:id>/cache/export-json/",
        api_views.DataStoreExportJSONView.as_view(),
        name="datastore-export-json",
    ),
    path(
        "datastores/<uuid:id>/fast-query/",
        api_views.DataStoreFastQueryView.as_view(),
        name="datastore-fast-query",
    ),


    # ==========================================================================
    # DASHBOARD ENDPOINTS
    # ==========================================================================
    # AI Generation
    path(
        "datastores/<uuid:id>/dashboard/generate/",
        api_views.DataStoreDashboardAIView.as_view(),
        name="dashboard-generate",
    ),
    
    # List/Create Saved Dashboards
    path(
        "datastores/<uuid:id>/dashboards/",
        api_views.DataStoreDashboardListView.as_view(),
        name="dashboard-list",
    ),
    
    # Detail/Update/Delete Dashboard
    path(
        "dashboards/<uuid:id>/",
        api_views.DashboardDetailView.as_view(),
        name="dashboard-detail",
    ),
    
    # ==========================================================================
    # POWER BI-LIKE DASHBOARD ENGINE ENDPOINTS
    # ==========================================================================
    # These provide Power BI-like functionality including:
    # - AI-powered single-prompt dashboard generation
    # - VertiPaq-like in-memory caching
    # - DAX measure evaluation
    # - Portable dashboard files (.dbia format)
    # - Time intelligence calculations
    
    # Generate complete dashboard from natural language prompt
    path(
        "datastores/<uuid:id>/powerbi/generate/",
        api_views.PowerBIDashboardGenerateView.as_view(),
        name="powerbi-generate",
    ),
    
    # Export dashboard as .dbia file (like .pbix)
    path(
        "dashboards/<uuid:id>/export/",
        api_views.PowerBIDashboardExportView.as_view(),
        name="powerbi-export",
    ),
    
    # Import dashboard from .dbia file
    path(
        "datastores/<uuid:id>/powerbi/import/",
        api_views.PowerBIDashboardImportView.as_view(),
        name="powerbi-import",
    ),
    
    # VertiPaq-like cache management
    path(
        "datastores/<uuid:id>/powerbi/cache/",
        api_views.PowerBICacheStatusView.as_view(),
        name="powerbi-cache-status",
    ),
    path(
        "datastores/<uuid:id>/powerbi/cache/import/",
        api_views.PowerBICacheImportView.as_view(),
        name="powerbi-cache-import",
    ),
    path(
        "datastores/<uuid:id>/powerbi/cache/invalidate/",
        api_views.PowerBICacheInvalidateView.as_view(),
        name="powerbi-cache-invalidate",
    ),
    
    # DAX measure evaluation
    path(
        "datastores/<uuid:id>/powerbi/measure/",
        api_views.PowerBIMeasureEvaluateView.as_view(),
        name="powerbi-measure",
    ),
    
    # Time intelligence calculations
    path(
        "datastores/<uuid:id>/powerbi/time-intelligence/",
        api_views.PowerBITimeIntelligenceView.as_view(),
        name="powerbi-time-intelligence",
    ),
    
    # Get dashboard widget data with filters
    path(
        "dashboards/<uuid:id>/data/",
        api_views.PowerBIDashboardDataView.as_view(),
        name="powerbi-dashboard-data",
    ),
    
    # Get visualization suggestions for a table
    path(
        "datastores/<uuid:id>/powerbi/suggest/<str:table_name>/",
        api_views.PowerBISuggestVisualizationsView.as_view(),
        name="powerbi-suggest-visualizations",
    ),
    
    # ==========================================================================
    # CELERY TASK MANAGEMENT ENDPOINTS
    # ==========================================================================
    # Background task status and management
    
    # Get status of any Celery task by ID
    path(
        "tasks/<str:task_id>/status/",
        api_views.CeleryTaskStatusView.as_view(),
        name="celery-task-status",
    ),
    
    # Trigger async indexing for a datastore
    path(
        "datastores/<uuid:id>/index-async/",
        api_views.DataStoreAsyncIndexView.as_view(),
        name="datastore-index-async",
    ),
    
    # Trigger async query execution
    path(
        "datastores/<uuid:id>/query-async/",
        api_views.DataStoreAsyncQueryView.as_view(),
        name="datastore-query-async",
    ),
    
    # Trigger async schema scan
    path(
        "datastores/<uuid:id>/scan-schema-async/",
        api_views.DataStoreAsyncSchemaScanView.as_view(),
        name="datastore-scan-schema-async",
    ),
    
    # ==========================================================================
    # ADVANCED DAX FORMULA BUILDER ENDPOINTS
    # ==========================================================================
    # Professional DAX formula building with:
    # - AI-powered formula generation (multi-LLM)
    # - Real-time validation with inline errors
    # - Autocomplete suggestions
    # - Pre-built measure templates
    # - Time intelligence wizard
    
    # Get all DAX functions with descriptions
    path(
        "dax/functions/",
        api_views.AdvancedDAXFunctionsView.as_view(),
        name="dax-functions",
    ),
    
    # Get pre-built measure templates
    path(
        "dax/templates/",
        api_views.AdvancedDAXTemplatesView.as_view(),
        name="dax-templates",
    ),
    
    # Get time intelligence wizard config
    path(
        "dax/time-intelligence/",
        api_views.AdvancedDAXTimeIntelligenceWizardView.as_view(),
        name="dax-time-intelligence-wizard",
    ),
    
    # Get available LLM providers for formula generation
    path(
        "dax/providers/",
        api_views.AdvancedDAXLLMProvidersView.as_view(),
        name="dax-llm-providers",
    ),
    
    # Validate a DAX formula
    path(
        "datastores/<uuid:id>/dax/validate/",
        api_views.AdvancedDAXValidateView.as_view(),
        name="dax-validate",
    ),
    
    # Generate formula with AI (multi-LLM)
    path(
        "datastores/<uuid:id>/dax/generate/",
        api_views.AdvancedDAXGenerateView.as_view(),
        name="dax-generate",
    ),
    
    # Get autocomplete suggestions
    path(
        "datastores/<uuid:id>/dax/autocomplete/",
        api_views.AdvancedDAXAutocompleteView.as_view(),
        name="dax-autocomplete",
    ),
    
    # Execute a DAX formula
    path(
        "datastores/<uuid:id>/dax/execute/",
        api_views.AdvancedDAXExecuteView.as_view(),
        name="dax-execute",
    ),
    
    # Get datastore schema for formula builder
    path(
        "datastores/<uuid:id>/dax/schema/",
        api_views.AdvancedDAXDataStoreSchemaView.as_view(),
        name="dax-schema",
    ),
    
    # ==========================================================================
    # DATA MODELING & RELATIONSHIP MANAGEMENT ENDPOINTS
    # ==========================================================================
    # Power BI-style data model management with:
    # - AI-powered relationship detection (multi-LLM)
    # - One-to-many, many-to-many relationships
    # - Cross-filtering direction control
    # - Role-playing dimensions with USERELATIONSHIP
    # - Interactive visual diagram (D3.js)
    
    # Analyze schema and detect relationships
    path(
        "datastores/<uuid:id>/data-model/analyze/",
        api_views.DataModelAnalyzeView.as_view(),
        name="data-model-analyze",
    ),
    
    # List all relationships / Create new relationship
    path(
        "datastores/<uuid:id>/data-model/relationships/",
        api_views.DataModelRelationshipsView.as_view(),
        name="data-model-relationships",
    ),
    
    # Get/Update/Delete specific relationship
    path(
        "datastores/<uuid:id>/data-model/relationships/<str:rel_id>/",
        api_views.DataModelRelationshipDetailView.as_view(),
        name="data-model-relationship-detail",
    ),
    
    # Toggle relationship active/inactive (for role-playing dimensions)
    path(
        "datastores/<uuid:id>/data-model/relationships/<str:rel_id>/toggle/",
        api_views.DataModelToggleRelationshipView.as_view(),
        name="data-model-relationship-toggle",
    ),
    
    # Set cross-filter direction
    path(
        "datastores/<uuid:id>/data-model/relationships/<str:rel_id>/cross-filter/",
        api_views.DataModelCrossFilterView.as_view(),
        name="data-model-cross-filter",
    ),
    
    # Get D3.js diagram data
    path(
        "datastores/<uuid:id>/data-model/diagram/",
        api_views.DataModelDiagramView.as_view(),
        name="data-model-diagram",
    ),
    
    # Generate USERELATIONSHIP DAX code
    path(
        "datastores/<uuid:id>/data-model/userelationship/",
        api_views.DataModelUseRelationshipDAXView.as_view(),
        name="data-model-userelationship",
    ),
    
    # ==========================================================================
    # TABLE CLASSIFICATION & METADATA (Phase 1)
    # ==========================================================================
    # Advanced table classification with:
    # - Pattern-based classification (Fact, Dimension, Bridge, SCD, etc.)
    # - Heuristic rules for schema analysis
    # - AI-powered classification for ambiguous cases
    # - Rich metadata management
    
    # Classify a single table
    path(
        "datastores/<uuid:id>/data-model/tables/<str:table_name>/classify/",
        api_views.TableClassifyView.as_view(),
        name="table-classify",
    ),
    
    # Classify all tables in datastore
    path(
        "datastores/<uuid:id>/data-model/tables/classify-all/",
        api_views.TableClassifyAllView.as_view(),
        name="table-classify-all",
    ),
    
    # Get/Update table metadata
    path(
        "datastores/<uuid:id>/data-model/tables/<str:table_name>/metadata/",
        api_views.TableMetadataView.as_view(),
        name="table-metadata",
    ),
]

