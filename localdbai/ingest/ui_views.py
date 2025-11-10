from django.views.generic import TemplateView


class HomeView(TemplateView):
    template_name = "ingest/index.html"


class DataStoreDetailPageView(TemplateView):
    template_name = "ingest/datastore_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["datastore_id"] = kwargs.get("id")
        return context
