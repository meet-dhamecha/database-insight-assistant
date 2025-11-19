from django.apps import AppConfig


class IngestConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'localdbai.ingest'
    
    def ready(self):
        """Import signal handlers when Django starts."""
        import localdbai.ingest.signals  # noqa: F401
