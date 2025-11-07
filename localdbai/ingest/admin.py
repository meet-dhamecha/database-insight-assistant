from django.contrib import admin

from .models import DataStore, OperationLog, TableProfile


@admin.register(DataStore)
class DataStoreAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "original_filename",
        "file_size",
        "uploaded_at",
    )
    search_fields = ("name", "original_filename")


@admin.register(TableProfile)
class TableProfileAdmin(admin.ModelAdmin):
    list_display = ("datastore", "table_name", "row_count", "updated_at")
    list_filter = ("datastore",)


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    list_display = ("id", "datastore", "action", "status", "created_at")
    list_filter = ("status",)
