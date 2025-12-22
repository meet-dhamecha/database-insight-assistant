import uuid

from django.db import models


class DataStore(models.Model):
    """Represents a database - either uploaded SQLite or connected online database."""

    # Database Types
    DB_TYPE_SQLITE = 'sqlite'
    DB_TYPE_POSTGRESQL = 'postgresql'
    DB_TYPE_MYSQL = 'mysql'
    DB_TYPE_MSSQL = 'mssql'
    
    DB_TYPE_CHOICES = [
        (DB_TYPE_SQLITE, 'SQLite'),
        (DB_TYPE_POSTGRESQL, 'PostgreSQL'),
        (DB_TYPE_MYSQL, 'MySQL'),
        (DB_TYPE_MSSQL, 'Microsoft SQL Server'),
    ]
    
    # Source Types
    SOURCE_LOCAL = 'local'
    SOURCE_ONLINE = 'online'
    
    SOURCE_CHOICES = [
        (SOURCE_LOCAL, 'Local File'),
        (SOURCE_ONLINE, 'Online Database'),
    ]
    
    # File Types for uploaded files
    FILE_TYPE_CHOICES = [
        ('sqlite', 'SQLite Database'),
        ('csv', 'CSV File'),
        ('json', 'JSON File'),
        ('xml', 'XML File'),
        ('sql', 'SQL File'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255, blank=True)
    
    # Source type - local file or online database
    source_type = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default=SOURCE_LOCAL,
        help_text="Whether this is a local file or online database"
    )
    
    # Database type - sqlite, postgresql, mysql, mssql
    db_type = models.CharField(
        max_length=20,
        choices=DB_TYPE_CHOICES,
        default=DB_TYPE_SQLITE,
        help_text="Type of database engine"
    )
    
    # For local files
    file_type = models.CharField(max_length=10, default='sqlite', choices=FILE_TYPE_CHOICES)
    db_file = models.FileField(upload_to="databases/", blank=True, null=True)
    file_size = models.BigIntegerField(default=0)
    checksum = models.CharField(max_length=64, blank=True)
    
    # For online databases
    connection_string = models.TextField(
        blank=True,
        help_text="Connection string for online databases (encrypted in production)"
    )
    host = models.CharField(max_length=255, blank=True)
    port = models.IntegerField(null=True, blank=True)
    database_name = models.CharField(max_length=255, blank=True)
    username = models.CharField(max_length=255, blank=True)
    # Password should be encrypted in production - stored in connection_string
    
    # Common fields
    uploaded_at = models.DateTimeField(auto_now_add=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    embedding_collection = models.CharField(max_length=255, unique=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    # Connection status for online databases
    is_connected = models.BooleanField(default=False)
    last_connection_error = models.TextField(blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        if self.is_online_database:
            return f"{self.name} ({self.get_db_type_display()} - Online)"
        return f"{self.name} ({self.original_filename})"
    
    @property
    def is_online_database(self) -> bool:
        """Check if this is an online database connection."""
        return self.source_type == self.SOURCE_ONLINE
    
    @property
    def is_local_file(self) -> bool:
        """Check if this is a local file upload."""
        return self.source_type == self.SOURCE_LOCAL
    
    @property
    def display_name(self) -> str:
        """Get display name for UI."""
        if self.is_online_database:
            return f"{self.name} ({self.database_name or 'Online'})"
        return self.original_filename or self.name
    
    @property
    def connection_info(self) -> dict:
        """Get connection info for display (without password)."""
        if not self.is_online_database:
            return {}
        return {
            'db_type': self.db_type,
            'host': self.host,
            'port': self.port,
            'database': self.database_name,
            'username': self.username,
        }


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


class AnalyticsDashboard(models.Model):
    """Stores user-created or AI-generated dashboards with multiple charts."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    datastore = models.ForeignKey(DataStore, on_delete=models.CASCADE, related_name='dashboards')
    
    # Store the entire layout/chart config as JSON to allow flexibility
    # Format: 
    # {
    #   "widgets": [
    #     { "type": "bar", "title": "Sales by Region", "x": "region", "y": "amount", "agg": "sum", "w": 6, "h": 4, "sql": "SELECT..." },
    #     ...
    #   ]
    # }
    layout_config = models.JSONField(default=dict)
    
    is_favorite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.datastore.name})"

