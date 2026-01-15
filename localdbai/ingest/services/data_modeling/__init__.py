"""
Data Modeling Module.

Provides Power BI-style data model relationship management:
- Relationship detection and management
- Role-playing dimensions
- Cross-filtering
- Visual ERD generation
- Advanced table classification
- Confidence scoring
"""

from .relationship_engine import (
    DataModelingEngine,
    RelationshipManager,
    RelationshipDetector,
    RelationshipDefinition,
    RelationshipType,
    CrossFilterDirection,
    RelationshipRole,
    RelationshipConfidence,
    ColumnInfo,
    TableInfo,
    DataModelDiagram,
    get_data_modeling_engine,
)

from .table_classifier import (
    TableClassifier,
    ClassificationResult,
    ClassificationSignals,
)

__all__ = [
    # Main engines
    'DataModelingEngine',
    'RelationshipManager',
    'RelationshipDetector',
    'TableClassifier',
    'get_data_modeling_engine',
    
    # Data classes
    'RelationshipDefinition',
    'RelationshipConfidence',
    'ColumnInfo',
    'TableInfo',
    'DataModelDiagram',
    'ClassificationResult',
    'ClassificationSignals',
    
    # Enums
    'RelationshipType',
    'CrossFilterDirection',
    'RelationshipRole',
]

