from django.views.generic import TemplateView


class HomeView(TemplateView):
    template_name = "ingest/index.html"


class DataStoreDetailPageView(TemplateView):
    template_name = "ingest/datastore_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["datastore_id"] = kwargs.get("id")
        return context


class PowerBIDashboardPageView(TemplateView):
    """
    Power BI-like Dashboard Builder Page.
    
    Provides a dedicated interface for:
    - AI-powered single-prompt dashboard generation
    - Managing saved dashboards
    - Importing/exporting dashboards
    - Real-time data visualization
    """
    template_name = "ingest/powerbi_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Pre-selected datastore if provided
        context["datastore_id"] = self.request.GET.get("datastore", None)
        return context
