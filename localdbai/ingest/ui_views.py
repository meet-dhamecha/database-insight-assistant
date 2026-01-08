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


class AdvancedDAXBuilderPageView(TemplateView):
    """
    Advanced DAX Formula Builder Page.
    
    Provides a professional interface for:
    - Visual formula editor with autocomplete
    - Time intelligence wizard (DATEADD, PARALLELPERIOD, SAMEPERIODLASTYEAR)
    - Advanced functions (CALCULATE, FILTER, ALL, RELATED)
    - Formula validation with inline error messages
    - Pre-built measure templates library
    - AI-powered formula generation (multi-LLM)
    """
    template_name = "ingest/advanced_dax_builder.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["datastore_id"] = self.request.GET.get("datastore", None)
        return context


class DataModelingPageView(TemplateView):
    """
    Data Modeling & Relationship Management Page.
    
    Provides a professional interface for:
    - Interactive visual relationship diagram (D3.js force-directed graph)
    - One-to-many, many-to-many relationships
    - Cross-filtering direction control (Single/Both)
    - Role-playing dimensions (e.g., Order Date, Ship Date using same Date table)
    - Inactive relationships that activate via DAX USERELATIONSHIP
    - AI-powered relationship detection (multi-LLM)
    """
    template_name = "ingest/data_modeling.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["datastore_id"] = self.request.GET.get("datastore", None)
        return context
