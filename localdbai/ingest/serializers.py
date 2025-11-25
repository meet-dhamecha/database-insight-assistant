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
        ]

    def get_download_url(self, obj) -> str:
        request = self.context.get("request") if hasattr(self, "context") else None
        if request:
            return request.build_absolute_uri(f'/api/datastores/{obj.id}/download/')
        return f'/api/datastores/{obj.id}/download/'


class UploadSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.FileField(), allow_empty=False
    )


class QuerySerializer(serializers.Serializer):
    question = serializers.CharField()
    related_datastores = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True
    )

