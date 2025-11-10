from django.urls import path

from .ui_views import DataStoreDetailPageView, HomeView

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("datastores/<uuid:id>/", DataStoreDetailPageView.as_view(), name="datastore-detail-page"),
]

