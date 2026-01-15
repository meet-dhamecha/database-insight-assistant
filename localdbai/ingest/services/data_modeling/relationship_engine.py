"""
Data Modeling & Relationship Management Engine.

Implements Power BI-style data model relationships:
- One-to-many (1:*) and Many-to-many (*:*) relationships
- Cross-filtering direction control (Single/Both)
- Role-playing dimensions (e.g., Order Date, Ship Date)
- Inactive relationships that activate via DAX USERELATIONSHIP
- AI-powered relationship detection with multi-LLM support
- Visual relationship diagram data generation

Relationship Types:
1. ONE_TO_ONE (1:1) - Unique keys on both sides
2. ONE_TO_MANY (1:*) - Primary key to foreign key
3. MANY_TO_MANY (*:*) - Often needs bridge table

Cross-Filter Direction:
- SINGLE: Filters flow one direction (from -> to)
- BOTH: Bidirectional filtering

Role-Playing Dimensions:
- Same dimension table used multiple times
- E.g., Date table linked to OrderDate, ShipDate, DeliveryDate
- Only one active relationship per pair at a time
- Others activated via USERELATIONSHIP in DAX
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Set
from uuid import UUID

logger = logging.getLogger(__name__)


# =============================================================================
# ENUMS AND DATA CLASSES
# =============================================================================

class RelationshipType(Enum):
    """Cardinality types for table relationships."""
    ONE_TO_ONE = "1:1"
    ONE_TO_MANY = "1:*"
    MANY_TO_ONE = "*:1"
    MANY_TO_MANY = "*:*"


class CrossFilterDirection(Enum):
    """Cross-filter direction for relationship."""
    SINGLE = "single"
    BOTH = "both"


class RelationshipRole(Enum):
    """Role of the relationship in data model."""
    PRIMARY = "primary"           # Main active relationship
    ROLE_PLAYING = "role_playing" # Inactive, activated via DAX
    BRIDGE = "bridge"             # Part of many-to-many bridge


@dataclass
class ColumnInfo:
    """Information about a column for relationship detection."""
    name: str
    data_type: str
    is_primary_key: bool = False
    is_foreign_key: bool = False
    is_unique: bool = False
    null_percentage: float = 0.0
    distinct_count: int = 0
    sample_values: List[Any] = field(default_factory=list)


@dataclass
class RelationshipConfidence:
    """
    Detailed confidence breakdown for relationship detection.
    
    Each factor has a weight that sums to 1.0:
    - fk_constraint_match: 0.30 (strongest signal)
    - name_pattern_match: 0.20
    - data_type_match: 0.15
    - cardinality_valid: 0.15
    - value_overlap_score: 0.10
    - semantic_similarity: 0.10
    """
    fk_constraint_match: float = 0.0   # FK constraint from DB metadata (0-1)
    name_pattern_match: float = 0.0    # Column name pattern matching (0-1)
    data_type_match: float = 0.0       # Data types are compatible (0-1)
    cardinality_valid: float = 0.0     # Many-side has higher cardinality (0-1)
    value_overlap_score: float = 0.0   # FK values exist in PK table (0-1)
    semantic_similarity: float = 0.0   # AI/embedding semantic match (0-1)
    
    # Weights for each factor
    WEIGHTS = {
        'fk_constraint_match': 0.30,
        'name_pattern_match': 0.20,
        'data_type_match': 0.15,
        'cardinality_valid': 0.15,
        'value_overlap_score': 0.10,
        'semantic_similarity': 0.10,
    }
    
    @property
    def total(self) -> float:
        """Calculate weighted total confidence score (0-1)."""
        return (
            self.fk_constraint_match * self.WEIGHTS['fk_constraint_match'] +
            self.name_pattern_match * self.WEIGHTS['name_pattern_match'] +
            self.data_type_match * self.WEIGHTS['data_type_match'] +
            self.cardinality_valid * self.WEIGHTS['cardinality_valid'] +
            self.value_overlap_score * self.WEIGHTS['value_overlap_score'] +
            self.semantic_similarity * self.WEIGHTS['semantic_similarity']
        )
    
    @property
    def strength(self) -> str:
        """Get relationship strength indicator."""
        score = self.total
        if score >= 0.85:
            return "strong"
        elif score >= 0.65:
            return "moderate"
        return "weak"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage/API."""
        return {
            'fk_constraint_match': self.fk_constraint_match,
            'name_pattern_match': self.name_pattern_match,
            'data_type_match': self.data_type_match,
            'cardinality_valid': self.cardinality_valid,
            'value_overlap_score': self.value_overlap_score,
            'semantic_similarity': self.semantic_similarity,
            'total': self.total,
            'strength': self.strength,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'RelationshipConfidence':
        """Create from dictionary."""
        return cls(
            fk_constraint_match=data.get('fk_constraint_match', 0.0),
            name_pattern_match=data.get('name_pattern_match', 0.0),
            data_type_match=data.get('data_type_match', 0.0),
            cardinality_valid=data.get('cardinality_valid', 0.0),
            value_overlap_score=data.get('value_overlap_score', 0.0),
            semantic_similarity=data.get('semantic_similarity', 0.0),
        )


@dataclass
class TableInfo:
    """Information about a table for relationship detection."""
    name: str
    columns: List[ColumnInfo]
    row_count: int = 0
    
    def get_column(self, name: str) -> Optional[ColumnInfo]:
        for col in self.columns:
            if col.name.lower() == name.lower():
                return col
        return None
    
    def get_key_columns(self) -> List[ColumnInfo]:
        """Get columns that are likely keys."""
        return [c for c in self.columns if c.is_primary_key or c.is_unique or 
                c.name.lower().endswith('_id') or c.name.lower() == 'id']


@dataclass
class RelationshipDefinition:
    """Complete definition of a table relationship."""
    id: Optional[str] = None
    from_table: str = ""
    from_column: str = ""
    to_table: str = ""
    to_column: str = ""
    relationship_type: RelationshipType = RelationshipType.ONE_TO_MANY
    cross_filter_direction: CrossFilterDirection = CrossFilterDirection.SINGLE
    is_active: bool = True
    role_name: Optional[str] = None  # For role-playing dimensions
    role: RelationshipRole = RelationshipRole.PRIMARY
    confidence: float = 1.0  # For AI-detected relationships
    created_by: str = "system"  # "user", "system", "ai", "fk_constraint", "pattern", "self_reference"
    confidence_breakdown: Dict[str, float] = field(default_factory=dict)  # Detailed scoring
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "from_table": self.from_table,
            "from_column": self.from_column,
            "to_table": self.to_table,
            "to_column": self.to_column,
            "relationship_type": self.relationship_type.value,
            "cross_filter_direction": self.cross_filter_direction.value,
            "is_active": self.is_active,
            "role_name": self.role_name,
            "role": self.role.value,
            "confidence": self.confidence,
            "created_by": self.created_by,
        }
        # Include confidence breakdown if available
        if self.confidence_breakdown:
            result["confidence_breakdown"] = self.confidence_breakdown
            result["strength"] = self._calculate_strength()
        return result
    
    def _calculate_strength(self) -> str:
        """Calculate strength based on confidence breakdown."""
        if not self.confidence_breakdown:
            if self.confidence >= 0.85:
                return "strong"
            elif self.confidence >= 0.65:
                return "moderate"
            return "weak"
        
        # Use RelationshipConfidence weights to calculate total
        total = sum(
            self.confidence_breakdown.get(k, 0) * w
            for k, w in [
                ('fk_constraint_match', 0.30),
                ('name_pattern_match', 0.20),
                ('data_type_match', 0.15),
                ('cardinality_valid', 0.15),
                ('value_overlap_score', 0.10),
                ('semantic_similarity', 0.10),
            ]
        )
        
        if total >= 0.85:
            return "strong"
        elif total >= 0.65:
            return "moderate"
        return "weak"
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'RelationshipDefinition':
        return cls(
            id=data.get("id"),
            from_table=data.get("from_table", ""),
            from_column=data.get("from_column", ""),
            to_table=data.get("to_table", ""),
            to_column=data.get("to_column", ""),
            relationship_type=RelationshipType(data.get("relationship_type", "1:*")),
            cross_filter_direction=CrossFilterDirection(data.get("cross_filter_direction", "single")),
            is_active=data.get("is_active", True),
            role_name=data.get("role_name"),
            role=RelationshipRole(data.get("role", "primary")),
            confidence=data.get("confidence", 1.0),
            created_by=data.get("created_by", "system"),
            confidence_breakdown=data.get("confidence_breakdown", {}),
        )
    
    @property
    def key(self) -> str:
        """Unique key for this relationship."""
        return f"{self.from_table}.{self.from_column}->{self.to_table}.{self.to_column}"



@dataclass
class DataModelDiagram:
    """Data for rendering the visual relationship diagram."""
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    layout_hints: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "layout_hints": self.layout_hints,
        }


# =============================================================================
# RELATIONSHIP DETECTION PATTERNS
# =============================================================================

# Common patterns for foreign key detection
FK_PATTERNS = [
    # Standard patterns: table_id, tableId, table_fk
    (r'^(.+?)_id$', r'{}_id'),
    (r'^(.+?)Id$', r'{}Id'),
    (r'^(.+?)_fk$', r'{}_fk'),
    (r'^fk_(.+?)$', r'fk_{}'),
    
    # With prefix: customer_customer_id -> customer.id
    (r'^(.+?)_(.+?)_id$', r'{}_id'),
    
    # Reference patterns: customer_ref, product_reference  
    (r'^(.+?)_ref$', r'{}_ref'),
    (r'^(.+?)_reference$', r'{}_reference'),
]

# Common dimension/fact table indicators
DIMENSION_INDICATORS = ['dim_', 'dimension_', 'd_', '_dim', 'lookup_', 'ref_']
FACT_INDICATORS = ['fact_', 'fct_', 'f_', '_fact', 'trans_', 'sales_', 'orders_']
DATE_INDICATORS = ['date', 'calendar', 'time', 'period']


# =============================================================================
# RELATIONSHIP DETECTION ENGINE
# =============================================================================

class RelationshipDetector:
    """
    Detects relationships between tables using multiple strategies:
    1. Column name pattern matching
    2. Data type and uniqueness analysis  
    3. Value overlap analysis
    4. AI-powered semantic analysis (multi-LLM)
    """
    
    def __init__(self, datastore_id: str = None):
        self.datastore_id = datastore_id
        self._llm_manager = None
    
    @property
    def llm_manager(self):
        if self._llm_manager is None:
            try:
                from localdbai.ingest.services.agents.llm_providers import get_llm_manager
                self._llm_manager = get_llm_manager()
            except Exception as e:
                logger.warning(f"LLM manager not available: {e}")
        return self._llm_manager
    
    def detect_relationships(
        self,
        tables: List[TableInfo],
        use_ai: bool = True,
        check_data_overlap: bool = True,
        include_self_references: bool = True,
        fk_constraints: List[Dict] = None,
    ) -> List[RelationshipDefinition]:
        """
        Detect relationships between tables using multiple strategies.
        
        Args:
            tables: List of table info with column details
            use_ai: Whether to use AI for semantic detection
            check_data_overlap: Whether to analyze actual data overlap
            include_self_references: Whether to detect self-referencing relationships
            fk_constraints: Optional list of FK constraints from database metadata
            
        Returns:
            List of detected relationship definitions with confidence scores
        """
        relationships = []
        processed_pairs: Set[str] = set()
        
        # 0. FK constraints from database (highest confidence)
        if fk_constraints:
            fk_rels = self._detect_by_fk_constraints(tables, fk_constraints)
            for rel in fk_rels:
                pair_key = f"{rel.from_table}.{rel.from_column}->{rel.to_table}.{rel.to_column}"
                if pair_key not in processed_pairs:
                    relationships.append(rel)
                    processed_pairs.add(pair_key)
        
        # 1. Pattern-based detection
        pattern_rels = self._detect_by_patterns(tables)
        for rel in pattern_rels:
            pair_key = f"{rel.from_table}.{rel.from_column}->{rel.to_table}.{rel.to_column}"
            if pair_key not in processed_pairs:
                relationships.append(rel)
                processed_pairs.add(pair_key)
        
        # 2. Primary key / Foreign key inference
        pk_fk_rels = self._detect_by_keys(tables)
        for rel in pk_fk_rels:
            pair_key = f"{rel.from_table}.{rel.from_column}->{rel.to_table}.{rel.to_column}"
            if pair_key not in processed_pairs:
                relationships.append(rel)
                processed_pairs.add(pair_key)
        
        # 3. Self-referencing detection (hierarchies like org charts, categories)
        if include_self_references:
            self_rels = self._detect_self_references(tables)
            for rel in self_rels:
                pair_key = f"{rel.from_table}.{rel.from_column}->{rel.to_table}.{rel.to_column}"
                if pair_key not in processed_pairs:
                    relationships.append(rel)
                    processed_pairs.add(pair_key)
        
        # 4. Role-playing dimension detection
        role_playing_rels = self._detect_role_playing_dimensions(tables)
        for rel in role_playing_rels:
            pair_key = f"{rel.from_table}.{rel.from_column}->{rel.to_table}.{rel.to_column}"
            if pair_key not in processed_pairs:
                relationships.append(rel)
                processed_pairs.add(pair_key)
        
        # 5. AI-powered detection for remaining possibilities
        if use_ai and self.llm_manager:
            ai_rels = self._detect_by_ai(tables, existing_relationships=relationships)
            for rel in ai_rels:
                pair_key = f"{rel.from_table}.{rel.from_column}->{rel.to_table}.{rel.to_column}"
                if pair_key not in processed_pairs:
                    relationships.append(rel)
                    processed_pairs.add(pair_key)
        
        # Assign IDs and calculate enhanced confidence scores
        for i, rel in enumerate(relationships):
            if not rel.id:
                rel.id = f"rel_{i}_{rel.from_table}_{rel.to_table}"
            
            # Build confidence breakdown
            rel.confidence_breakdown = self._calculate_confidence_breakdown(rel, tables)
        
        return relationships
    
    def _detect_by_fk_constraints(
        self,
        tables: List[TableInfo],
        fk_constraints: List[Dict]
    ) -> List[RelationshipDefinition]:
        """
        Detect relationships from database FK constraints.
        These have the highest confidence as they're defined in the database.
        
        Args:
            tables: List of TableInfo
            fk_constraints: List of dicts with keys:
                - from_table, from_column, to_table, to_column
        """
        relationships = []
        table_map = {t.name.lower(): t for t in tables}
        
        for fk in fk_constraints:
            from_table = fk.get('from_table', '').lower()
            to_table = fk.get('to_table', '').lower()
            
            # Verify tables exist
            if from_table not in table_map or to_table not in table_map:
                continue
            
            # Determine relationship type
            rel_type = RelationshipType.MANY_TO_ONE
            is_self_ref = from_table == to_table
            
            rel = RelationshipDefinition(
                from_table=fk.get('from_table', ''),
                from_column=fk.get('from_column', ''),
                to_table=fk.get('to_table', ''),
                to_column=fk.get('to_column', ''),
                relationship_type=rel_type,
                confidence=0.98,  # Highest confidence for DB-defined FKs
                created_by="fk_constraint",
            )
            
            # Self-referencing relationships are typically for hierarchies
            if is_self_ref:
                rel.role_name = "Parent-Child Hierarchy"
            
            relationships.append(rel)
        
        return relationships
    
    def _detect_self_references(self, tables: List[TableInfo]) -> List[RelationshipDefinition]:
        """
        Detect self-referencing relationships (hierarchies).
        
        Common patterns:
        - parent_id -> id (organizational hierarchy)
        - manager_id -> employee_id (reporting structure)
        - category_parent_id -> category_id (nested categories)
        """
        relationships = []
        
        # Self-reference column patterns
        SELF_REF_PATTERNS = [
            # (column_pattern, parent_col_suffix, target_col_name)
            (r'^parent_?id$', 'parent_id', 'id'),
            (r'^parent_(.+)_id$', 'parent_{}_id', '{}_id'),
            (r'^manager_?id$', 'manager_id', 'id'),
            (r'^supervisor_?id$', 'supervisor_id', 'id'),
            (r'^reports_?to_?id$', 'reports_to_id', 'id'),
            (r'^(.+)_parent_?id$', '{}_parent_id', '{}_id'),
            (r'^parent_(.+)$', 'parent_{}', '{}'),
        ]
        
        for table in tables:
            pk_col = self._find_primary_key(table)
            if not pk_col:
                continue
            
            pk_name = pk_col.name.lower()
            
            for col in table.columns:
                col_lower = col.name.lower()
                
                # Skip the primary key itself
                if col_lower == pk_name:
                    continue
                
                # Check for self-reference patterns
                is_self_ref = False
                
                # Pattern 1: parent_id pointing to id
                if col_lower in ['parent_id', 'parentid', 'parent']:
                    is_self_ref = True
                
                # Pattern 2: parent_{table}_id or {table}_parent_id
                table_lower = table.name.lower()
                if f'parent_{table_lower}_id' == col_lower or f'{table_lower}_parent_id' == col_lower:
                    is_self_ref = True
                
                # Pattern 3: manager_id, supervisor_id, reports_to_id (for employee tables)
                if col_lower in ['manager_id', 'managerid', 'supervisor_id', 'supervisorid', 
                                 'reports_to_id', 'reportstoid', 'reports_to']:
                    is_self_ref = True
                
                # Pattern 4: Check if column name contains 'parent' and ends with '_id'
                if 'parent' in col_lower and col_lower.endswith('_id'):
                    is_self_ref = True
                
                if is_self_ref:
                    # Verify data types are compatible
                    if self._are_types_compatible(col.data_type, pk_col.data_type):
                        rel = RelationshipDefinition(
                            from_table=table.name,
                            from_column=col.name,
                            to_table=table.name,  # Self-reference
                            to_column=pk_col.name,
                            relationship_type=RelationshipType.MANY_TO_ONE,
                            confidence=0.85,
                            created_by="self_reference",
                            role_name="Hierarchy",
                        )
                        relationships.append(rel)
        
        return relationships
    
    def _calculate_confidence_breakdown(
        self,
        rel: RelationshipDefinition,
        tables: List[TableInfo]
    ) -> Dict[str, float]:
        """Calculate detailed confidence breakdown for a relationship."""
        
        breakdown = {
            'fk_constraint_match': 0.0,
            'name_pattern_match': 0.0,
            'data_type_match': 0.0,
            'cardinality_valid': 0.0,
            'value_overlap_score': 0.0,
            'semantic_similarity': 0.0,
        }
        
        # FK constraint match
        if rel.created_by == 'fk_constraint':
            breakdown['fk_constraint_match'] = 1.0
        
        # Name pattern match
        if rel.created_by in ['pattern', 'key_analysis']:
            breakdown['name_pattern_match'] = 0.8
        elif rel.created_by == 'self_reference':
            breakdown['name_pattern_match'] = 0.7
        elif rel.created_by == 'role_playing_detection':
            breakdown['name_pattern_match'] = 0.6
        
        # Data type compatibility
        from_table = next((t for t in tables if t.name == rel.from_table), None)
        to_table = next((t for t in tables if t.name == rel.to_table), None)
        
        if from_table and to_table:
            from_col = from_table.get_column(rel.from_column)
            to_col = to_table.get_column(rel.to_column)
            
            if from_col and to_col:
                if self._are_types_compatible(from_col.data_type, to_col.data_type):
                    breakdown['data_type_match'] = 1.0
                else:
                    breakdown['data_type_match'] = 0.3
            
            # Cardinality check (many side should have >= rows than one side for proper FK)
            if from_table.row_count > 0 and to_table.row_count > 0:
                if from_table.row_count >= to_table.row_count:
                    breakdown['cardinality_valid'] = 1.0
                else:
                    # Fewer FKs than PKs is unusual but possible
                    breakdown['cardinality_valid'] = 0.7
        
        # AI-detected relationships get semantic similarity score
        if rel.created_by == 'ai':
            breakdown['semantic_similarity'] = rel.confidence
        
        return breakdown
    
    def _are_types_compatible(self, type1: str, type2: str) -> bool:
        """Check if two data types are compatible for a relationship."""
        type1 = type1.lower() if type1 else ''
        type2 = type2.lower() if type2 else ''
        
        # Same type
        if type1 == type2:
            return True
        
        # Integer types
        int_types = ['int', 'integer', 'bigint', 'smallint', 'tinyint', 'serial', 'bigserial']
        if any(t in type1 for t in int_types) and any(t in type2 for t in int_types):
            return True
        
        # String types
        str_types = ['char', 'varchar', 'text', 'string', 'nvarchar', 'nchar']
        if any(t in type1 for t in str_types) and any(t in type2 for t in str_types):
            return True
        
        # UUID types
        uuid_types = ['uuid', 'guid', 'uniqueidentifier']
        if any(t in type1 for t in uuid_types) and any(t in type2 for t in uuid_types):
            return True
        
        return False
    
    def _detect_by_patterns(self, tables: List[TableInfo]) -> List[RelationshipDefinition]:
        """Detect relationships by column name patterns."""
        relationships = []
        table_names = {t.name.lower(): t for t in tables}
        # Also create variations (singular/plural)
        table_variations = {}
        for name, tbl in table_names.items():
            table_variations[name] = tbl
            # Add singular form if plural
            if name.endswith('s') and len(name) > 2:
                table_variations[name[:-1]] = tbl
            # Add plural form if singular
            table_variations[name + 's'] = tbl
        
        for table in tables:
            for col in table.columns:
                col_lower = col.name.lower()
                
                # Skip if column is just 'id' (primary key, not FK)
                if col_lower == 'id':
                    continue
                
                # Check for standard FK patterns
                for pattern, _ in FK_PATTERNS:
                    match = re.match(pattern, col_lower)
                    if match:
                        referred_table = match.group(1)
                        
                        # Skip self-references
                        if referred_table == table.name.lower():
                            continue
                        
                        # Look for the referenced table (including variations)
                        ref_table = table_variations.get(referred_table)
                        if ref_table and ref_table.name != table.name:
                            pk_col = self._find_primary_key(ref_table)
                            if pk_col:
                                rel = RelationshipDefinition(
                                    from_table=table.name,
                                    from_column=col.name,
                                    to_table=ref_table.name,
                                    to_column=pk_col.name,
                                    relationship_type=RelationshipType.MANY_TO_ONE,
                                    confidence=0.85,
                                    created_by="pattern",
                                )
                                relationships.append(rel)
                                break
                
                # Also check for direct column name matching table names
                if col_lower.endswith('_id') and col_lower != 'id':
                    base_name = col_lower.replace('_id', '')
                    ref_table = table_variations.get(base_name)
                    if ref_table and ref_table.name != table.name:
                        # Check if we already found this relationship
                        existing = [r for r in relationships 
                                   if r.from_table == table.name and r.to_table == ref_table.name]
                        if not existing:
                            pk_col = self._find_primary_key(ref_table)
                            if pk_col:
                                rel = RelationshipDefinition(
                                    from_table=table.name,
                                    from_column=col.name,
                                    to_table=ref_table.name,
                                    to_column=pk_col.name,
                                    relationship_type=RelationshipType.MANY_TO_ONE,
                                    confidence=0.8,
                                    created_by="pattern",
                                )
                                relationships.append(rel)
        
        return relationships
    
    def _detect_by_keys(self, tables: List[TableInfo]) -> List[RelationshipDefinition]:
        """Detect relationships by analyzing key columns."""
        relationships = []
        
        # Build a map of potential primary keys
        pk_map: Dict[str, Tuple[TableInfo, ColumnInfo]] = {}
        table_name_map = {t.name.lower(): t for t in tables}
        
        for table in tables:
            pk = self._find_primary_key(table)
            if pk:
                pk_map[table.name.lower()] = (table, pk)
        
        # Look for foreign keys pointing to these PKs
        for table in tables:
            for col in table.columns:
                col_lower = col.name.lower()
                
                # Skip obvious primary keys
                if col_lower == 'id':
                    continue
                
                # Check if this looks like a FK (ends with _id or is marked as FK)
                is_potential_fk = col.is_foreign_key or col_lower.endswith('_id')
                
                if is_potential_fk:
                    # Extract the base name
                    col_base = col_lower.replace('_id', '').replace('id', '').strip('_')
                    
                    # Skip if it would be a self-reference
                    if col_base == table.name.lower():
                        continue
                    
                    # Try to find matching table
                    for table_name, (ref_table, ref_col) in pk_map.items():
                        # Skip self-references
                        if ref_table.name == table.name:
                            continue
                        
                        # Match if column base matches table name or singular/plural form
                        matches = (
                            col_base == table_name or
                            col_base == table_name.rstrip('s') or
                            col_base + 's' == table_name or
                            table_name.startswith(col_base)
                        )
                        
                        if matches:
                            rel = RelationshipDefinition(
                                from_table=table.name,
                                from_column=col.name,
                                to_table=ref_table.name,
                                to_column=ref_col.name,
                                relationship_type=RelationshipType.MANY_TO_ONE,
                                confidence=0.9,
                                created_by="key_analysis",
                            )
                            relationships.append(rel)
                            break
        
        return relationships
    
    def _detect_role_playing_dimensions(self, tables: List[TableInfo]) -> List[RelationshipDefinition]:
        """
        Detect role-playing dimensions.
        E.g., Date table connected to OrderDate, ShipDate, DeliveryDate
        """
        relationships = []
        
        # Find potential dimension tables (especially date)
        dimension_tables = []
        for table in tables:
            name_lower = table.name.lower()
            if any(ind in name_lower for ind in DATE_INDICATORS):
                dimension_tables.append(table)
            elif any(ind in name_lower for ind in DIMENSION_INDICATORS):
                dimension_tables.append(table)
        
        # Find fact tables with multiple columns referencing same dimension
        for table in tables:
            if table in dimension_tables:
                continue
            
            # Look for multiple date-like columns
            date_columns = [
                col for col in table.columns
                if 'date' in col.name.lower() or 'time' in col.name.lower()
            ]
            
            if len(date_columns) >= 2:
                # This table has multiple date columns - potential for role-playing
                for dim_table in dimension_tables:
                    if any(ind in dim_table.name.lower() for ind in DATE_INDICATORS):
                        dim_pk = self._find_primary_key(dim_table)
                        if dim_pk:
                            # First date column is active
                            is_first = True
                            for date_col in date_columns:
                                rel = RelationshipDefinition(
                                    from_table=table.name,
                                    from_column=date_col.name,
                                    to_table=dim_table.name,
                                    to_column=dim_pk.name,
                                    relationship_type=RelationshipType.MANY_TO_ONE,
                                    is_active=is_first,
                                    role=RelationshipRole.ROLE_PLAYING if not is_first else RelationshipRole.PRIMARY,
                                    role_name=date_col.name if not is_first else None,
                                    confidence=0.75,
                                    created_by="role_playing_detection",
                                )
                                relationships.append(rel)
                                is_first = False
        
        return relationships
    
    def _detect_by_ai(
        self,
        tables: List[TableInfo],
        existing_relationships: List[RelationshipDefinition]
    ) -> List[RelationshipDefinition]:
        """Use AI to detect semantic relationships."""
        if not self.llm_manager:
            return []
        
        # Build context for LLM
        schema_text = self._build_schema_text(tables)
        existing_text = self._build_existing_relationships_text(existing_relationships)
        
        prompt = f"""You are a data modeling expert. Analyze this database schema and identify any MISSING relationships.

SCHEMA:
{schema_text}

ALREADY DETECTED RELATIONSHIPS:
{existing_text}

RULES:
1. Look for semantic relationships not caught by name patterns
2. Consider business logic relationships
3. Identify many-to-many relationships needing bridge tables
4. Flag potential role-playing dimensions

Respond with JSON array (only NEW relationships not in the existing list):
{{
    "relationships": [
        {{
            "from_table": "table_name",
            "from_column": "column_name",
            "to_table": "table_name",
            "to_column": "column_name",
            "type": "1:*" or "*:1" or "1:1" or "*:*",
            "confidence": 0.0-1.0,
            "reasoning": "Brief explanation"
        }}
    ]
}}

If no additional relationships found, return empty array.
"""
        
        try:
            from localdbai.ingest.services.agents.llm_providers import Message, MessageRole, LLMConfig
            
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a data modeling expert. Always respond with valid JSON."),
                Message(role=MessageRole.USER, content=prompt),
            ]
            
            response = self.llm_manager.chat(
                messages,
                config=LLMConfig(temperature=0.2, max_tokens=2000),
                fallback=True,
            )
            
            result = response.to_json()
            ai_rels = result.get("relationships", [])
            
            relationships = []
            for rel_data in ai_rels:
                rel = RelationshipDefinition(
                    from_table=rel_data.get("from_table", ""),
                    from_column=rel_data.get("from_column", ""),
                    to_table=rel_data.get("to_table", ""),
                    to_column=rel_data.get("to_column", ""),
                    relationship_type=self._parse_relationship_type(rel_data.get("type", "1:*")),
                    confidence=rel_data.get("confidence", 0.7),
                    created_by="ai",
                )
                relationships.append(rel)
            
            return relationships
            
        except Exception as e:
            logger.exception("AI relationship detection failed")
            return []
    
    def _find_primary_key(self, table: TableInfo) -> Optional[ColumnInfo]:
        """Find the primary key column of a table."""
        # Check explicit PK
        for col in table.columns:
            if col.is_primary_key:
                return col
        
        # Check for 'id' column
        for col in table.columns:
            if col.name.lower() == 'id':
                return col
        
        # Check for table_name_id pattern
        for col in table.columns:
            if col.name.lower() == f"{table.name.lower()}_id":
                return col
        
        return None
    
    def _parse_relationship_type(self, type_str: str) -> RelationshipType:
        """Parse relationship type string."""
        type_map = {
            "1:1": RelationshipType.ONE_TO_ONE,
            "1:*": RelationshipType.ONE_TO_MANY,
            "*:1": RelationshipType.MANY_TO_ONE,
            "*:*": RelationshipType.MANY_TO_MANY,
            "one-to-one": RelationshipType.ONE_TO_ONE,
            "one-to-many": RelationshipType.ONE_TO_MANY,
            "many-to-one": RelationshipType.MANY_TO_ONE,
            "many-to-many": RelationshipType.MANY_TO_MANY,
        }
        return type_map.get(type_str.lower(), RelationshipType.ONE_TO_MANY)
    
    def _build_schema_text(self, tables: List[TableInfo]) -> str:
        """Build schema text for LLM."""
        lines = []
        for table in tables:
            cols = [f"  - {col.name} ({col.data_type}{'*' if col.is_primary_key else ''})"
                    for col in table.columns[:15]]
            lines.append(f"Table: {table.name} ({table.row_count} rows)")
            lines.extend(cols)
            lines.append("")
        return "\n".join(lines)
    
    def _build_existing_relationships_text(self, relationships: List[RelationshipDefinition]) -> str:
        """Build existing relationships text."""
        if not relationships:
            return "None detected yet"
        return "\n".join([f"- {r.from_table}.{r.from_column} -> {r.to_table}.{r.to_column} ({r.relationship_type.value})"
                         for r in relationships])


# =============================================================================
# RELATIONSHIP MANAGER
# =============================================================================

class RelationshipManager:
    """
    Manages data model relationships for a datastore.
    
    Features:
    - CRUD operations for relationships
    - Role-playing dimension management
    - Cross-filter propagation
    - Visual diagram data generation
    """
    
    def __init__(self, datastore_id: str):
        self.datastore_id = datastore_id
        self._relationships: Dict[str, RelationshipDefinition] = {}
    
    def load_relationships(self, relationships_data: List[Dict]) -> None:
        """Load relationships from stored data."""
        self._relationships = {}
        for data in relationships_data:
            rel = RelationshipDefinition.from_dict(data)
            self._relationships[rel.key] = rel
    
    def save_relationship(self, relationship: RelationshipDefinition) -> RelationshipDefinition:
        """Save or update a relationship."""
        if not relationship.id:
            import uuid
            relationship.id = str(uuid.uuid4())[:8]
        
        # Handle role-playing: ensure only one active relationship per table pair
        if relationship.from_table and relationship.to_table:
            existing_active = [r for r in self._relationships.values()
                             if r.from_table == relationship.from_table
                             and r.to_table == relationship.to_table
                             and r.is_active and r.id != relationship.id]
            
            if relationship.is_active and existing_active:
                # Deactivate existing relationships for this pair
                for existing in existing_active:
                    existing.is_active = False
                    existing.role = RelationshipRole.ROLE_PLAYING
                    if not existing.role_name:
                        existing.role_name = existing.from_column
        
        self._relationships[relationship.key] = relationship
        return relationship
    
    def delete_relationship(self, relationship_id: str) -> bool:
        """Delete a relationship by ID."""
        to_delete = None
        for key, rel in self._relationships.items():
            if rel.id == relationship_id:
                to_delete = key
                break
        
        if to_delete:
            del self._relationships[to_delete]
            return True
        return False
    
    def get_relationship(self, relationship_id: str) -> Optional[RelationshipDefinition]:
        """Get a relationship by ID."""
        for rel in self._relationships.values():
            if rel.id == relationship_id:
                return rel
        return None
    
    def get_all_relationships(self) -> List[RelationshipDefinition]:
        """Get all relationships."""
        return list(self._relationships.values())
    
    def get_active_relationships(self) -> List[RelationshipDefinition]:
        """Get only active relationships."""
        return [r for r in self._relationships.values() if r.is_active]
    
    def get_inactive_relationships(self) -> List[RelationshipDefinition]:
        """Get inactive (role-playing) relationships."""
        return [r for r in self._relationships.values() if not r.is_active]
    
    def get_relationships_for_table(self, table_name: str) -> List[RelationshipDefinition]:
        """Get all relationships involving a table."""
        return [r for r in self._relationships.values()
                if r.from_table == table_name or r.to_table == table_name]
    
    def toggle_relationship_active(self, relationship_id: str) -> Optional[RelationshipDefinition]:
        """Toggle a relationship's active status."""
        rel = self.get_relationship(relationship_id)
        if not rel:
            return None
        
        if not rel.is_active:
            # Activating this relationship - deactivate others for same pair
            for other in self._relationships.values():
                if (other.from_table == rel.from_table and 
                    other.to_table == rel.to_table and
                    other.is_active and other.id != rel.id):
                    other.is_active = False
                    other.role = RelationshipRole.ROLE_PLAYING
                    if not other.role_name:
                        other.role_name = other.from_column
        
        rel.is_active = not rel.is_active
        rel.role = RelationshipRole.PRIMARY if rel.is_active else RelationshipRole.ROLE_PLAYING
        return rel
    
    def set_cross_filter_direction(
        self, 
        relationship_id: str, 
        direction: CrossFilterDirection
    ) -> Optional[RelationshipDefinition]:
        """Set the cross-filter direction for a relationship."""
        rel = self.get_relationship(relationship_id)
        if rel:
            rel.cross_filter_direction = direction
        return rel
    
    def to_diagram_data(self, tables: List[Dict]) -> DataModelDiagram:
        """
        Generate D3.js-compatible diagram data.
        
        Returns nodes (tables) and edges (relationships) for visualization.
        """
        nodes = []
        edges = []
        
        # Create nodes for each table
        for i, table in enumerate(tables):
            node = {
                "id": table.get("name", f"table_{i}"),
                "name": table.get("name", f"Unknown Table {i}"),
                "columns": table.get("columns", []),
                "row_count": table.get("row_count", 0),
                "type": self._classify_table_type(table.get("name", "")),
                "x": 100 + (i % 4) * 250,  # Initial layout hint
                "y": 100 + (i // 4) * 200,
            }
            nodes.append(node)
        
        # Create edges for each relationship
        for rel in self._relationships.values():
            edge = {
                "id": rel.id,
                # D3.js fields
                "source": rel.from_table,
                "target": rel.to_table,
                # Frontend display fields
                "from_table": rel.from_table,
                "to_table": rel.to_table,
                "from_column": rel.from_column,
                "to_column": rel.to_column,
                "source_column": rel.from_column,
                "target_column": rel.to_column,
                "relationship_type": rel.relationship_type.value,
                "type": rel.relationship_type.value,
                "cross_filter": rel.cross_filter_direction.value,
                "cross_filter_direction": rel.cross_filter_direction.value,
                "is_active": rel.is_active,
                "role_name": rel.role_name,
                "role": rel.role.value,
                "confidence": rel.confidence,
                "created_by": rel.created_by,
                "style": "solid" if rel.is_active else "dashed",
            }
            edges.append(edge)
        
        return DataModelDiagram(
            nodes=nodes,
            edges=edges,
            layout_hints={
                "node_width": 200,
                "node_height": 150,
                "spacing": 50,
            }
        )
    
    def _classify_table_type(self, table_name: str) -> str:
        """Classify table as fact, dimension, or bridge."""
        name_lower = table_name.lower()
        
        if any(ind in name_lower for ind in FACT_INDICATORS):
            return "fact"
        elif any(ind in name_lower for ind in DIMENSION_INDICATORS):
            return "dimension"
        elif any(ind in name_lower for ind in DATE_INDICATORS):
            return "dimension_date"
        elif 'bridge' in name_lower or 'junction' in name_lower or 'link' in name_lower:
            return "bridge"
        else:
            return "table"
    
    def generate_userelationship_dax(self, relationship_id: str, measure_expression: str) -> str:
        """
        Generate DAX code using USERELATIONSHIP for an inactive relationship.
        
        Args:
            relationship_id: ID of the inactive relationship
            measure_expression: The measure to evaluate
            
        Returns:
            DAX expression with USERELATIONSHIP
        """
        rel = self.get_relationship(relationship_id)
        if not rel or rel.is_active:
            return measure_expression
        
        return f"""CALCULATE(
    {measure_expression},
    USERELATIONSHIP({rel.from_table}[{rel.from_column}], {rel.to_table}[{rel.to_column}])
)"""
    
    def export_relationships(self) -> List[Dict]:
        """Export all relationships as JSON-serializable list."""
        return [rel.to_dict() for rel in self._relationships.values()]


# =============================================================================
# MAIN DATA MODELING ENGINE
# =============================================================================

class DataModelingEngine:
    """
    Main engine for data modeling and relationship management.
    
    Features:
    - Automatic relationship detection (multi-LLM)
    - Manual relationship management
    - Role-playing dimensions
    - Visual diagram generation
    - DAX USERELATIONSHIP support
    """
    
    def __init__(self, datastore_id: str = None):
        self.datastore_id = datastore_id
        self.detector = RelationshipDetector(datastore_id)
        self.manager = RelationshipManager(datastore_id)
    
    def analyze_schema(
        self,
        tables: List[Dict],
        use_ai: bool = True,
    ) -> Dict[str, Any]:
        """
        Analyze schema and detect relationships.
        
        Args:
            tables: List of table dictionaries with columns
            use_ai: Whether to use AI for detection
            
        Returns:
            Analysis result with detected relationships
        """
        # Convert to TableInfo objects
        table_infos = []
        for table_data in tables:
            columns = []
            for col_data in table_data.get("columns", []):
                col = ColumnInfo(
                    name=col_data.get("name", ""),
                    data_type=col_data.get("type", col_data.get("dtype", "unknown")),
                    is_primary_key=col_data.get("is_primary_key", False),
                    is_foreign_key=col_data.get("is_foreign_key", False),
                    is_unique=col_data.get("is_unique", False),
                )
                columns.append(col)
            
            table_info = TableInfo(
                name=table_data.get("name", ""),
                columns=columns,
                row_count=table_data.get("row_count", 0),
            )
            table_infos.append(table_info)
        
        # Detect relationships
        relationships = self.detector.detect_relationships(
            tables=table_infos,
            use_ai=use_ai,
        )
        
        # Load into manager
        for rel in relationships:
            self.manager.save_relationship(rel)
        
        # Generate diagram data
        diagram = self.manager.to_diagram_data(tables)
        
        return {
            "relationships": [r.to_dict() for r in relationships],
            "diagram": diagram.to_dict(),
            "summary": {
                "total_tables": len(tables),
                "total_relationships": len(relationships),
                "active_relationships": len([r for r in relationships if r.is_active]),
                "role_playing_relationships": len([r for r in relationships if r.role == RelationshipRole.ROLE_PLAYING]),
            }
        }
    
    def create_relationship(self, relationship_data: Dict) -> Dict[str, Any]:
        """Create a new relationship."""
        rel = RelationshipDefinition.from_dict(relationship_data)
        rel.created_by = "user"
        saved = self.manager.save_relationship(rel)
        return {
            "success": True,
            "relationship": saved.to_dict(),
        }
    
    def update_relationship(self, relationship_id: str, updates: Dict) -> Dict[str, Any]:
        """Update an existing relationship."""
        rel = self.manager.get_relationship(relationship_id)
        if not rel:
            return {"success": False, "error": "Relationship not found"}
        
        # Apply updates
        if "cross_filter_direction" in updates:
            rel.cross_filter_direction = CrossFilterDirection(updates["cross_filter_direction"])
        if "is_active" in updates:
            if updates["is_active"] != rel.is_active:
                self.manager.toggle_relationship_active(relationship_id)
        if "role_name" in updates:
            rel.role_name = updates["role_name"]
        
        return {
            "success": True,
            "relationship": rel.to_dict(),
        }
    
    def delete_relationship(self, relationship_id: str) -> Dict[str, Any]:
        """Delete a relationship."""
        success = self.manager.delete_relationship(relationship_id)
        return {
            "success": success,
            "error": None if success else "Relationship not found",
        }
    
    def get_diagram_data(self, tables: List[Dict]) -> Dict[str, Any]:
        """Get D3.js-compatible diagram data."""
        diagram = self.manager.to_diagram_data(tables)
        return diagram.to_dict()
    
    def get_all_relationships(self) -> List[Dict]:
        """Get all relationships."""
        return [r.to_dict() for r in self.manager.get_all_relationships()]
    
    def load_relationships(self, relationships_data: List[Dict]) -> None:
        """Load relationships from stored data."""
        self.manager.load_relationships(relationships_data)
    
    def generate_userelationship_dax(
        self,
        inactive_relationship_id: str,
        measure_expression: str
    ) -> str:
        """Generate DAX with USERELATIONSHIP for inactive relationships."""
        return self.manager.generate_userelationship_dax(
            inactive_relationship_id,
            measure_expression
        )


# =============================================================================
# SINGLETON ACCESS
# =============================================================================

_engines: Dict[str, DataModelingEngine] = {}


def get_data_modeling_engine(datastore_id: str) -> DataModelingEngine:
    """Get or create a DataModelingEngine for a datastore."""
    if datastore_id not in _engines:
        _engines[datastore_id] = DataModelingEngine(datastore_id)
    return _engines[datastore_id]
