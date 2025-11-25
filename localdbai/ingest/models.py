import uuid

from django.db import models


class DataStore(models.Model):
    """Represents an uploaded SQLite database."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=10, default='sqlite', choices=[
        ('sqlite', 'SQLite Database'),
        ('csv', 'CSV File'),
        ('json', 'JSON File'),
        ('xml', 'XML File'),
        ('sql', 'SQL File'),
    ])
    db_file = models.FileField(upload_to="databases/")
    file_size = models.BigIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)
    embedding_collection = models.CharField(max_length=255, unique=True)
    metadata = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.original_filename})"


class TableProfile(models.Model):
    """Stores extracted table-level metadata for quick lookup."""

    datastore = models.ForeignKey(
        DataStore, related_name="tables", on_delete=models.CASCADE
    )
    table_name = models.CharField(max_length=255)
    schema_sql = models.TextField(blank=True)
    column_details = models.JSONField(default=dict, blank=True)
    row_count = models.BigIntegerField(default=0)
    sample_rows = models.JSONField(default=list, blank=True)
    quality_score = models.IntegerField(default=100)
    quality_report = models.JSONField(default=dict, blank=True)
    embedding_reference = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("datastore", "table_name")
        ordering = ["table_name"]

    def __str__(self) -> str:
        return f"{self.table_name} @ {self.datastore.name}"


class OperationLog(models.Model):
    """Captures natural-language driven operations for auditability."""

    STATUS_PENDING = "pending"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_SUCCESS, "Success"),
        (STATUS_FAILED, "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    datastore = models.ForeignKey(
        DataStore,
        related_name="operations",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    related_datastores = models.JSONField(default=list, blank=True)
    acting_user = models.CharField(max_length=128, blank=True)
    action = models.CharField(max_length=128)
    prompt = models.TextField()
    llm_plan = models.JSONField(default=dict, blank=True)
    execution_payload = models.JSONField(default=dict, blank=True)
    response_payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Operation {self.id} ({self.status})"

# Create your models here.
