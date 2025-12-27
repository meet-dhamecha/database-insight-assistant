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
    # LLAMAINDEX INTEGRATION ENDPOINTS
    # ==========================================================================
    # LlamaIndex provides advanced AI capabilities including:
    # - Text-to-SQL: Natural language to SQL conversion
    # - Schema Search: Semantic search over database schemas
    # - Agent Query: Complex multi-step query handling
    # - Hybrid Query: Combined document + SQL querying
    
    # Status endpoint - check LlamaIndex availability
    path(
        "llamaindex/status/",
        api_views.LlamaIndexStatusView.as_view(),
        name="llamaindex-status",
    ),
    
    # Unified query endpoint (auto-selects best approach)
    path(
        "datastores/<uuid:id>/llamaindex/query/",
        api_views.LlamaIndexQueryView.as_view(),
        name="llamaindex-query",
    ),
    
    # Text-to-SQL specific endpoint
    path(
        "datastores/<uuid:id>/llamaindex/text-to-sql/",
        api_views.LlamaIndexTextToSQLView.as_view(),
        name="llamaindex-text-to-sql",
    ),
    
    # Schema semantic search
    path(
        "datastores/<uuid:id>/llamaindex/schema-search/",
        api_views.LlamaIndexSchemaSearchView.as_view(),
        name="llamaindex-schema-search",
    ),
    
    # Agent-based complex queries
    path(
        "datastores/<uuid:id>/llamaindex/agent/",
        api_views.LlamaIndexAgentQueryView.as_view(),
        name="llamaindex-agent",
    ),
    
    # Hybrid (document + SQL) queries
    path(
        "datastores/<uuid:id>/llamaindex/hybrid/",
        api_views.LlamaIndexHybridQueryView.as_view(),
        name="llamaindex-hybrid",
    ),
    
    # Cache management
    path(
        "datastores/<uuid:id>/llamaindex/clear-cache/",
        api_views.LlamaIndexClearCacheView.as_view(),
        name="llamaindex-clear-cache",
    ),
    
    # Build/rebuild schema index
    path(
        "datastores/<uuid:id>/llamaindex/build-index/",
        api_views.LlamaIndexBuildIndexView.as_view(),
        name="llamaindex-build-index",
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


