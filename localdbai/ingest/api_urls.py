from django.urls import path

from . import api_views


urlpatterns = [
    path("health/", api_views.HealthCheckView.as_view(), name="health-check"),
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
    path(
        "datastores/<uuid:id>/query/",
        api_views.DataStoreQueryView.as_view(),
        name="datastore-query",
    ),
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
]

