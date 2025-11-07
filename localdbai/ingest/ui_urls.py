from django.urls import path

from .ui_views import HomeView

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
]

