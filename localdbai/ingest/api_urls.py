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
]


