from rest_framework import serializers

from .models import DataStore, TableProfile


class TableProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = TableProfile
        fields = [
            "table_name",
            "schema_sql",
            "column_details",
            "row_count",
            "sample_rows",
            "quality_score",
            "quality_report",
            "updated_at",
        ]


class DataStoreSerializer(serializers.ModelSerializer):
    tables = TableProfileSerializer(many=True, read_only=True)
    download_url = serializers.SerializerMethodField()
    is_online = serializers.SerializerMethodField()
    connection_info = serializers.SerializerMethodField()
    display_name = serializers.SerializerMethodField()
    db_type_display = serializers.CharField(source='get_db_type_display', read_only=True)

    class Meta:
        model = DataStore
        fields = [
            "id",
            "name",
            "original_filename",
            "file_type",
            "file_size",
            "uploaded_at",
            "metadata",
            "tables",
            "download_url",
            # New fields for online databases
            "source_type",
            "db_type",
            "db_type_display",
            "is_online",
            "is_connected",
            "connection_info",
            "display_name",
            "host",
            "port",
            "database_name",
            "last_synced_at",
            "last_connection_error",
        ]

    def get_download_url(self, obj) -> str:
        # Only local files can be downloaded
        if obj.is_online_database:
            return None
        request = self.context.get("request") if hasattr(self, "context") else None
        if request:
            return request.build_absolute_uri(f'/api/datastores/{obj.id}/download/')
        return f'/api/datastores/{obj.id}/download/'
    
    def get_is_online(self, obj) -> bool:
        return obj.is_online_database
    
    def get_connection_info(self, obj) -> dict:
        if not obj.is_online_database:
            return None
        return obj.connection_info
    
    def get_display_name(self, obj) -> str:
        return obj.display_name


class DataStoreConnectSerializer(serializers.Serializer):
    """Serializer for connecting to online databases."""
    name = serializers.CharField(max_length=255, help_text="Display name for this connection")
    connection_string = serializers.CharField(help_text="Database connection string")
    db_type = serializers.ChoiceField(
        choices=[
            ('postgresql', 'PostgreSQL'),
            ('mysql', 'MySQL'),
            ('mssql', 'Microsoft SQL Server'),
        ],
        required=False,
        help_text="Database type (auto-detected from connection string if not provided)"
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class UploadSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.FileField(), allow_empty=False
    )


class QuerySerializer(serializers.Serializer):
    question = serializers.CharField()
    related_datastores = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True
    )
    llm_provider = serializers.ChoiceField(
        choices=[
            ('gemini', 'Gemini'),
            ('groq', 'Groq'),
            ('huggingface', 'HuggingFace'),
            ('openrouter', 'OpenRouter'),
        ],
        required=False,
        default='gemini',
        help_text="LLM provider to use for generating SQL queries"
    )


class OnlineQuerySerializer(serializers.Serializer):
    """Serializer for executing SQL queries on online databases."""
    sql = serializers.CharField(help_text="SQL query to execute")
    limit = serializers.IntegerField(default=1000, min_value=1, max_value=10000)


class PaginationSerializer(serializers.Serializer):
    """Serializer for pagination parameters."""
    limit = serializers.IntegerField(default=250, min_value=1, max_value=1000)
    offset = serializers.IntegerField(default=0, min_value=0)
    order_by = serializers.CharField(required=False, allow_blank=True)


from .models import AnalyticsDashboard


class AnalyticsDashboardSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalyticsDashboard
        fields = [
            "id",
            "name",
            "description",
            "datastore",
            "layout_config",
            "is_favorite",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

