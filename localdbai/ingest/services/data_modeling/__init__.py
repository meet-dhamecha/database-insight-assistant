"""
Data Modeling Module.

Provides Power BI-style data model relationship management:
- Relationship detection and management
- Role-playing dimensions
- Cross-filtering
- Visual ERD generation
"""

from .relationship_engine import (
    DataModelingEngine,
    RelationshipManager,
    RelationshipDetector,
    RelationshipDefinition,
    RelationshipType,
    CrossFilterDirection,
    RelationshipRole,
    get_data_modeling_engine,
)

__all__ = [
    'DataModelingEngine',
    'RelationshipManager',
    'RelationshipDetector',
    'RelationshipDefinition',
    'RelationshipType',
    'CrossFilterDirection',
    'RelationshipRole',
    'get_data_modeling_engine',
]
