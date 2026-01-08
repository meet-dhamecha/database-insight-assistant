from django.urls import path

from .ui_views import (
    DataStoreDetailPageView,
    HomeView,
    PowerBIDashboardPageView,
    AdvancedDAXBuilderPageView,
    DataModelingPageView,
)

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("datastores/<uuid:id>/", DataStoreDetailPageView.as_view(), name="datastore-detail-page"),
    path("dashboard/", PowerBIDashboardPageView.as_view(), name="powerbi-dashboard"),
    path("dax-builder/", AdvancedDAXBuilderPageView.as_view(), name="advanced-dax-builder"),
    path("data-modeling/", DataModelingPageView.as_view(), name="data-modeling"),
]
