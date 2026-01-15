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
    """
    Stores user-created or AI-generated dashboards with multiple charts.
    
    Enhanced for Power BI-like functionality:
    - Complete widget configurations
    - DAX-like measures
    - Data model relationships
    - Auto-refresh settings
    - Sharing/export capabilities
    """
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    datastore = models.ForeignKey(DataStore, on_delete=models.CASCADE, related_name='dashboards')
    
    # Store the entire dashboard configuration as JSON (similar to .pbix structure)
    # Format: 
    # {
    #   "widgets": [
    #     { "id": "w1", "type": "bar", "title": "Sales by Region", 
    #       "table": "orders", "x_column": "region", "y_column": "amount", 
    #       "aggregation": "sum", "w": 6, "h": 4, "sql": "SELECT..." },
    #     ...
    #   ],
    #   "measures": [
    #     { "name": "Total Sales", "expression": "SUM(Sales[Amount])", "format_string": "$#,##0" },
    #     ...
    #   ],
    #   "relationships": [
    #     { "from_table": "orders", "from_column": "customer_id", 
    #       "to_table": "customers", "to_column": "id", "type": "many-to-one" },
    #     ...
    #   ],
    #   "filters": [
    #     { "table": "orders", "column": "date", "type": "date_range" },
    #     ...
    #   ],
    #   "theme": "default"
    # }
    layout_config = models.JSONField(default=dict)
    
    # Power BI-like features
    is_favorite = models.BooleanField(default=False)
    is_shared = models.BooleanField(default=False, help_text="Whether dashboard is publicly shareable")
    share_link = models.CharField(max_length=100, blank=True, help_text="Unique share link identifier")
    
    # Auto-refresh settings (like Power BI scheduled refresh)
    auto_refresh = models.BooleanField(default=False)
    refresh_interval_minutes = models.IntegerField(default=30, help_text="Auto-refresh interval in minutes")
    last_refresh = models.DateTimeField(null=True, blank=True)
    
    # Version tracking for export/import compatibility
    version = models.CharField(max_length=20, default="1.0")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-created_at"]
        verbose_name = "Analytics Dashboard"
        verbose_name_plural = "Analytics Dashboards"

    def __str__(self):
        return f"{self.name} ({self.datastore.name})"
    
    @property
    def widget_count(self) -> int:
        """Get the number of widgets in this dashboard."""
        return len(self.layout_config.get('widgets', []))
    
    @property
    def measure_count(self) -> int:
        """Get the number of DAX measures defined."""
        return len(self.layout_config.get('measures', []))
    
    def get_widgets(self) -> list:
        """Get all widget configurations."""
        return self.layout_config.get('widgets', [])
    
    def get_measures(self) -> list:
        """Get all measure definitions."""
        return self.layout_config.get('measures', [])
    
    def get_relationships(self) -> list:
        """Get data model relationships."""
        return self.layout_config.get('relationships', [])
    
    def generate_share_link(self) -> str:
        """Generate a unique share link for this dashboard."""
        import hashlib
        import time
        link_data = f"{self.id}-{time.time()}"
        self.share_link = hashlib.sha256(link_data.encode()).hexdigest()[:16]
        self.is_shared = True
        self.save(update_fields=['share_link', 'is_shared'])
        return self.share_link


# =============================================================================
# ADVANCED DATA MODELING MODELS (Phase 1)
# =============================================================================

class TableClassification(models.TextChoices):
    """
    Advanced table classification types extending beyond basic Fact/Dimension.
    """
    # Primary Types
    FACT = 'fact', 'Fact Table'
    DIMENSION = 'dimension', 'Dimension Table'
    DATE = 'date', 'Date/Time Dimension'
    
    # Specialized Types
    BRIDGE = 'bridge', 'Bridge Table (Many-to-Many)'
    JUNK_DIMENSION = 'junk_dimension', 'Junk Dimension'
    DEGENERATE_DIMENSION = 'degenerate', 'Degenerate Dimension'
    
    # Slowly Changing Dimensions
    SCD_TYPE_1 = 'scd_type_1', 'SCD Type 1 (Overwrite)'
    SCD_TYPE_2 = 'scd_type_2', 'SCD Type 2 (Historical)'
    SCD_TYPE_3 = 'scd_type_3', 'SCD Type 3 (Previous Value)'
    SCD_TYPE_6 = 'scd_type_6', 'SCD Type 6 (Hybrid)'
    
    # Special Purpose
    MINI_DIMENSION = 'mini_dimension', 'Mini-Dimension'
    ROLE_PLAYING = 'role_playing', 'Role-Playing Dimension'
    CONFORMED = 'conformed', 'Conformed Dimension'
    FACTLESS_FACT = 'factless_fact', 'Factless Fact Table'
    AGGREGATE = 'aggregate', 'Aggregate Table'
    STAGING = 'staging', 'Staging Table'
    LOOKUP = 'lookup', 'Lookup Table'
    UNKNOWN = 'unknown', 'Unknown/Unclassified'


class TableMetadata(models.Model):
    """
    Rich metadata for tables including business descriptions, 
    ownership, and classification information.
    """
    table_profile = models.OneToOneField(
        TableProfile, 
        on_delete=models.CASCADE, 
        related_name='extended_metadata'
    )
    
    # Classification
    classification = models.CharField(
        max_length=50,
        choices=TableClassification.choices,
        default=TableClassification.UNKNOWN,
        help_text="Table classification type (Fact, Dimension, SCD, etc.)"
    )
    classification_confidence = models.FloatField(
        default=0.0,
        help_text="Confidence score for auto-classification (0.0-1.0)"
    )
    classification_method = models.CharField(
        max_length=50,
        default='manual',
        help_text="How classification was determined: manual, ai, pattern, heuristic"
    )
    
    # Descriptions
    business_description = models.TextField(
        blank=True,
        help_text="Business-friendly description of the table"
    )
    technical_description = models.TextField(
        blank=True,
        help_text="Technical notes about the table structure"
    )
    
    # Ownership & Responsibility
    data_owner = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Person/team responsible for data quality"
    )
    data_steward = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Person/team managing data definitions"
    )
    owning_team = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Team owning this data asset"
    )
    
    # Source & Refresh Information
    source_system = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Origin system of the data"
    )
    refresh_frequency = models.CharField(
        max_length=50, 
        blank=True,
        help_text="How often data is refreshed (e.g., daily, hourly)"
    )
    last_refresh_at = models.DateTimeField(
        null=True, 
        blank=True,
        help_text="When data was last refreshed"
    )
    
    # Data Sensitivity Classification
    DATA_CLASSIFICATION_CHOICES = [
        ('public', 'Public'),
        ('internal', 'Internal'),
        ('confidential', 'Confidential'),
        ('restricted', 'Restricted'),
        ('pii', 'Contains PII'),
        ('pci', 'Contains PCI Data'),
        ('hipaa', 'Contains HIPAA Data'),
    ]
    data_sensitivity = models.CharField(
        max_length=50,
        choices=DATA_CLASSIFICATION_CHOICES,
        default='internal',
        help_text="Data sensitivity/classification level"
    )
    
    # Tags & Categories
    tags = models.JSONField(
        default=list, 
        blank=True,
        help_text="List of tags for categorization"
    )
    glossary_terms = models.JSONField(
        default=list, 
        blank=True,
        help_text="Links to business glossary terms"
    )
    
    # SCD-specific fields
    scd_effective_date_column = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Column name for SCD effective date"
    )
    scd_end_date_column = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Column name for SCD end date"
    )
    scd_current_flag_column = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Column name for SCD current record flag"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Table Metadata"
        verbose_name_plural = "Table Metadata"
    
    def __str__(self):
        return f"Metadata for {self.table_profile.table_name}"


class ColumnMetadata(models.Model):
    """
    Rich metadata for individual columns including business names,
    calculations, and sensitivity information.
    """
    table_metadata = models.ForeignKey(
        TableMetadata,
        on_delete=models.CASCADE,
        related_name='columns'
    )
    column_name = models.CharField(max_length=255)
    
    # Names & Descriptions
    business_name = models.CharField(
        max_length=255, 
        blank=True,
        help_text="Business-friendly name for the column"
    )
    business_description = models.TextField(
        blank=True,
        help_text="Business description of what this column represents"
    )
    technical_description = models.TextField(
        blank=True,
        help_text="Technical notes about the column"
    )
    
    # Calculation/Derivation Logic
    is_derived = models.BooleanField(
        default=False,
        help_text="Whether this is a calculated/derived column"
    )
    calculation_logic = models.TextField(
        blank=True,
        help_text="SQL/DAX expression for derived columns"
    )
    depends_on = models.JSONField(
        default=list, 
        blank=True,
        help_text="List of columns this depends on: ['table.column', ...]"
    )
    
    # Data Sensitivity
    is_pii = models.BooleanField(
        default=False,
        help_text="Contains Personally Identifiable Information"
    )
    is_sensitive = models.BooleanField(
        default=False,
        help_text="Contains sensitive business data"
    )
    sensitivity_level = models.CharField(
        max_length=50, 
        blank=True,
        help_text="Specific sensitivity classification"
    )
    masking_required = models.BooleanField(
        default=False,
        help_text="Whether this column should be masked in reports"
    )
    masking_pattern = models.CharField(
        max_length=100, 
        blank=True,
        help_text="Pattern for masking (e.g., 'XXX-XX-####' for SSN)"
    )
    
    # Validation Rules
    validation_rules = models.JSONField(
        default=list, 
        blank=True,
        help_text="List of validation rules to apply"
    )
    allowed_values = models.JSONField(
        default=list, 
        blank=True,
        help_text="List of allowed/expected values"
    )
    
    # Tags
    tags = models.JSONField(default=list, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('table_metadata', 'column_name')
        ordering = ['column_name']
    
    def __str__(self):
        return f"{self.table_metadata.table_profile.table_name}.{self.column_name}"


class Relationship(models.Model):
    """
    Persistent storage for table relationships with full metadata.
    Stores relationships detected or created for a datastore.
    """
    
    # Relationship Types
    TYPE_ONE_TO_ONE = '1:1'
    TYPE_ONE_TO_MANY = '1:*'
    TYPE_MANY_TO_ONE = '*:1'
    TYPE_MANY_TO_MANY = '*:*'
    
    RELATIONSHIP_TYPE_CHOICES = [
        (TYPE_ONE_TO_ONE, 'One-to-One (1:1)'),
        (TYPE_ONE_TO_MANY, 'One-to-Many (1:*)'),
        (TYPE_MANY_TO_ONE, 'Many-to-One (*:1)'),
        (TYPE_MANY_TO_MANY, 'Many-to-Many (*:*)'),
    ]
    
    # Cross-filter Directions
    FILTER_SINGLE = 'single'
    FILTER_BOTH = 'both'
    FILTER_NONE = 'none'
    
    FILTER_DIRECTION_CHOICES = [
        (FILTER_SINGLE, 'Single Direction'),
        (FILTER_BOTH, 'Bidirectional'),
        (FILTER_NONE, 'No Filter Propagation'),
    ]
    
    # Relationship Roles
    ROLE_PRIMARY = 'primary'
    ROLE_ROLE_PLAYING = 'role_playing'
    ROLE_BRIDGE = 'bridge'
    
    ROLE_CHOICES = [
        (ROLE_PRIMARY, 'Primary (Active)'),
        (ROLE_ROLE_PLAYING, 'Role-Playing (Inactive by default)'),
        (ROLE_BRIDGE, 'Bridge (Many-to-Many resolver)'),
    ]
    
    # Strength indicators
    STRENGTH_STRONG = 'strong'
    STRENGTH_MODERATE = 'moderate'
    STRENGTH_WEAK = 'weak'
    
    STRENGTH_CHOICES = [
        (STRENGTH_STRONG, 'Strong'),
        (STRENGTH_MODERATE, 'Moderate'),
        (STRENGTH_WEAK, 'Weak'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    datastore = models.ForeignKey(
        DataStore,
        on_delete=models.CASCADE,
        related_name='relationships'
    )
    
    # From side (many side for *:1 relationships)
    from_table = models.CharField(max_length=255)
    from_column = models.CharField(max_length=255)
    
    # To side (one side for *:1 relationships)
    to_table = models.CharField(max_length=255)
    to_column = models.CharField(max_length=255)
    
    # Relationship configuration
    relationship_type = models.CharField(
        max_length=10,
        choices=RELATIONSHIP_TYPE_CHOICES,
        default=TYPE_MANY_TO_ONE
    )
    cross_filter_direction = models.CharField(
        max_length=20,
        choices=FILTER_DIRECTION_CHOICES,
        default=FILTER_SINGLE
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Active relationships are used by default in queries"
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_PRIMARY
    )
    role_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Name for role-playing relationships (e.g., 'ShipDate')"
    )
    
    # Confidence & Strength
    confidence_score = models.FloatField(
        default=1.0,
        help_text="Confidence in this relationship (0.0-1.0)"
    )
    strength = models.CharField(
        max_length=20,
        choices=STRENGTH_CHOICES,
        default=STRENGTH_MODERATE
    )
    
    # Detection metadata
    CREATED_BY_CHOICES = [
        ('user', 'User Created'),
        ('pattern', 'Pattern Detection'),
        ('fk_constraint', 'Foreign Key Constraint'),
        ('key_analysis', 'Key Analysis'),
        ('ai', 'AI Detection'),
        ('semantic', 'Semantic Similarity'),
        ('value_overlap', 'Value Overlap Analysis'),
        ('imported', 'Imported from Source'),
    ]
    created_by = models.CharField(
        max_length=50,
        choices=CREATED_BY_CHOICES,
        default='user'
    )
    detection_reasoning = models.TextField(
        blank=True,
        help_text="Explanation of how this relationship was detected"
    )
    
    # Confidence breakdown (for transparency)
    confidence_breakdown = models.JSONField(
        default=dict,
        blank=True,
        help_text="Breakdown of confidence factors"
    )
    """
    Example confidence_breakdown:
    {
        "fk_constraint_match": 0.3,   # Weight: 0.30
        "name_pattern_match": 0.2,    # Weight: 0.20
        "data_type_match": 0.15,      # Weight: 0.15
        "cardinality_valid": 0.15,    # Weight: 0.15
        "value_overlap_score": 0.1,   # Weight: 0.10
        "semantic_similarity": 0.1,   # Weight: 0.10
    }
    """
    
    # Validation status
    is_validated = models.BooleanField(
        default=False,
        help_text="Whether a user has validated this relationship"
    )
    validated_by = models.CharField(max_length=255, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    
    # Referential integrity stats
    integrity_violations = models.IntegerField(
        default=0,
        help_text="Count of FK values without matching PK"
    )
    last_integrity_check = models.DateTimeField(null=True, blank=True)
    
    # Description
    description = models.TextField(
        blank=True,
        help_text="User-provided description of the relationship"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('datastore', 'from_table', 'from_column', 'to_table', 'to_column')
        ordering = ['from_table', 'from_column']
        verbose_name = "Table Relationship"
        verbose_name_plural = "Table Relationships"
    
    def __str__(self):
        active_str = "" if self.is_active else " [Inactive]"
        return f"{self.from_table}.{self.from_column} → {self.to_table}.{self.to_column} ({self.relationship_type}){active_str}"
    
    @property
    def key(self) -> str:
        """Unique key for this relationship."""
        return f"{self.from_table}.{self.from_column}->{self.to_table}.{self.to_column}"
    
    def calculate_strength(self) -> str:
        """Calculate strength based on confidence score."""
        if self.confidence_score >= 0.85:
            return self.STRENGTH_STRONG
        elif self.confidence_score >= 0.65:
            return self.STRENGTH_MODERATE
        return self.STRENGTH_WEAK
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            'id': str(self.id),
            'from_table': self.from_table,
            'from_column': self.from_column,
            'to_table': self.to_table,
            'to_column': self.to_column,
            'relationship_type': self.relationship_type,
            'cross_filter_direction': self.cross_filter_direction,
            'is_active': self.is_active,
            'role': self.role,
            'role_name': self.role_name,
            'confidence_score': self.confidence_score,
            'strength': self.strength,
            'created_by': self.created_by,
            'is_validated': self.is_validated,
            'integrity_violations': self.integrity_violations,
            'description': self.description,
        }


class DataQualityMetrics(models.Model):
    """
    Stores data quality metrics for tables and columns.
    """
    
    METRIC_TYPE_CHOICES = [
        ('completeness', 'Completeness'),
        ('uniqueness', 'Uniqueness'),
        ('consistency', 'Consistency'),
        ('accuracy', 'Accuracy'),
        ('timeliness', 'Timeliness'),
        ('validity', 'Validity'),
    ]
    
    ENTITY_TYPE_CHOICES = [
        ('table', 'Table'),
        ('column', 'Column'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    datastore = models.ForeignKey(
        DataStore,
        on_delete=models.CASCADE,
        related_name='quality_metrics'
    )
    
    # Entity identification
    entity_type = models.CharField(
        max_length=20,
        choices=ENTITY_TYPE_CHOICES,
        default='table'
    )
    table_name = models.CharField(max_length=255)
    column_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Column name (empty for table-level metrics)"
    )
    
    # Overall quality score (0-100)
    quality_score = models.FloatField(
        default=100.0,
        help_text="Overall quality score (0-100)"
    )
    
    # Completeness metrics
    total_count = models.BigIntegerField(default=0)
    null_count = models.BigIntegerField(default=0)
    empty_count = models.BigIntegerField(default=0)
    completeness_pct = models.FloatField(
        default=100.0,
        help_text="Percentage of non-null values"
    )
    
    # Uniqueness metrics
    distinct_count = models.BigIntegerField(default=0)
    duplicate_count = models.BigIntegerField(default=0)
    uniqueness_pct = models.FloatField(
        default=0.0,
        help_text="Percentage of unique values"
    )
    
    # Value statistics (for numeric/date columns)
    min_value = models.CharField(max_length=255, blank=True)
    max_value = models.CharField(max_length=255, blank=True)
    avg_value = models.CharField(max_length=255, blank=True)
    median_value = models.CharField(max_length=255, blank=True)
    std_deviation = models.CharField(max_length=255, blank=True)
    
    # String statistics
    min_length = models.IntegerField(null=True, blank=True)
    max_length = models.IntegerField(null=True, blank=True)
    avg_length = models.FloatField(null=True, blank=True)
    
    # Pattern detection
    detected_pattern = models.CharField(
        max_length=100,
        blank=True,
        help_text="Detected data pattern (email, phone, uuid, etc.)"
    )
    pattern_match_pct = models.FloatField(
        null=True,
        blank=True,
        help_text="Percentage of values matching detected pattern"
    )
    
    # Outliers
    outlier_count = models.IntegerField(default=0)
    outlier_samples = models.JSONField(
        default=list,
        blank=True,
        help_text="Sample of outlier values"
    )
    
    # Value distribution (top N values)
    value_distribution = models.JSONField(
        default=dict,
        blank=True,
        help_text="Distribution of top values: {value: count}"
    )
    
    # Referential integrity (for FK columns)
    fk_violations_count = models.IntegerField(
        default=0,
        help_text="Orphan foreign key references"
    )
    fk_violation_samples = models.JSONField(
        default=list,
        blank=True,
        help_text="Sample of orphan FK values"
    )
    
    # Measurement metadata
    measured_at = models.DateTimeField(auto_now_add=True)
    measurement_duration_ms = models.IntegerField(
        default=0,
        help_text="How long the quality check took"
    )
    
    # Trend tracking
    previous_score = models.FloatField(
        null=True,
        blank=True,
        help_text="Previous quality score for trend analysis"
    )
    score_change = models.FloatField(
        null=True,
        blank=True,
        help_text="Change in score from previous measurement"
    )
    
    class Meta:
        ordering = ['-measured_at']
        verbose_name = "Data Quality Metric"
        verbose_name_plural = "Data Quality Metrics"
        indexes = [
            models.Index(fields=['datastore', 'table_name']),
            models.Index(fields=['datastore', 'table_name', 'column_name']),
            models.Index(fields=['measured_at']),
        ]
    
    def __str__(self):
        if self.column_name:
            return f"Quality: {self.table_name}.{self.column_name} ({self.quality_score:.1f}%)"
        return f"Quality: {self.table_name} ({self.quality_score:.1f}%)"
    
    @property
    def quality_grade(self) -> str:
        """Return letter grade based on quality score."""
        if self.quality_score >= 95:
            return 'A+'
        elif self.quality_score >= 90:
            return 'A'
        elif self.quality_score >= 85:
            return 'B+'
        elif self.quality_score >= 80:
            return 'B'
        elif self.quality_score >= 75:
            return 'C+'
        elif self.quality_score >= 70:
            return 'C'
        elif self.quality_score >= 60:
            return 'D'
        return 'F'
    
    @property
    def quality_status(self) -> str:
        """Return status indicator based on quality score."""
        if self.quality_score >= 90:
            return 'excellent'
        elif self.quality_score >= 80:
            return 'good'
        elif self.quality_score >= 70:
            return 'warning'
        return 'critical'

