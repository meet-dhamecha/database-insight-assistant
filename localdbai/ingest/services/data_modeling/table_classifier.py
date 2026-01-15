"""
Advanced Table Classification Engine.

Implements intelligent table classification that goes beyond basic Fact/Dimension:
- Pattern-based classification from table/column names
- Heuristic analysis of schema structure
- AI-powered classification using LLM
- SCD (Slowly Changing Dimension) type detection

Classification Types:
- Fact: Transaction/event tables with measures
- Dimension: Descriptive lookup tables
- Date: Calendar/time dimensions
- Bridge: Many-to-many resolver tables
- SCD Type 1/2/3/6: Slowly changing dimensions
- Junk Dimension: Combined low-cardinality flags
- Aggregate: Pre-aggregated summary tables
- Staging: ETL intermediate tables
- And more...
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)


# =============================================================================
# CLASSIFICATION PATTERNS & INDICATORS
# =============================================================================

# Table name patterns for each classification type
CLASSIFICATION_PATTERNS = {
    'fact': {
        'prefixes': ['fact_', 'fct_', 'f_', 'trans_', 'event_', 'trx_'],
        'suffixes': ['_fact', '_facts', '_transactions', '_events', '_log', '_history'],
        'contains': ['sales', 'orders', 'purchases', 'payments', 'shipments', 'bookings'],
    },
    'dimension': {
        'prefixes': ['dim_', 'dimension_', 'd_', 'lookup_', 'lkp_', 'ref_'],
        'suffixes': ['_dim', '_dimension', '_lookup', '_master', '_reference'],
        'contains': [],
    },
    'date': {
        'prefixes': ['date_', 'calendar_', 'time_', 'dt_'],
        'suffixes': ['_date', '_calendar', '_dates', '_time', '_period'],
        'contains': ['calendar', 'fiscal_period'],
    },
    'bridge': {
        'prefixes': ['bridge_', 'brg_', 'link_', 'junction_', 'xref_'],
        'suffixes': ['_bridge', '_link', '_junction', '_xref', '_mapping', '_association'],
        'contains': [],
    },
    'staging': {
        'prefixes': ['stg_', 'stage_', 'staging_', 'raw_', 'src_', 'tmp_', 'temp_'],
        'suffixes': ['_stg', '_stage', '_staging', '_raw', '_temp', '_tmp'],
        'contains': [],
    },
    'aggregate': {
        'prefixes': ['agg_', 'aggregate_', 'sum_', 'summary_'],
        'suffixes': ['_agg', '_aggregate', '_summary', '_rollup', '_cube'],
        'contains': [],
    },
}

# Column patterns for SCD detection
SCD_COLUMN_PATTERNS = {
    'effective_date': [
        'effective_date', 'valid_from', 'start_date', 'effective_from',
        'begin_date', 'from_date', 'effective_start'
    ],
    'end_date': [
        'end_date', 'valid_to', 'expiry_date', 'effective_to',
        'expire_date', 'to_date', 'effective_end'
    ],
    'current_flag': [
        'is_current', 'current_flag', 'is_active', 'active_flag',
        'current_ind', 'current_indicator', 'is_latest'
    ],
    'version': [
        'version', 'version_number', 'revision', 'row_version'
    ],
    'previous_value': [
        'previous_', 'prior_', 'old_', 'last_'
    ],
}

# Measure column indicators (for fact table detection)
MEASURE_PATTERNS = [
    'amount', 'total', 'sum', 'count', 'quantity', 'qty', 'price',
    'cost', 'revenue', 'profit', 'value', 'rate', 'percent', 'pct',
    'weight', 'volume', 'balance', 'fee', 'tax', 'discount'
]

# Date/Time column patterns
DATE_COLUMN_PATTERNS = [
    'date', 'datetime', 'timestamp', 'time', 'day', 'month', 'year',
    'created_at', 'updated_at', 'modified_at', 'deleted_at'
]


@dataclass
class ClassificationSignals:
    """Collected signals used for table classification."""
    # Table name patterns
    has_fact_prefix: bool = False
    has_fact_suffix: bool = False
    has_dimension_prefix: bool = False
    has_dimension_suffix: bool = False
    has_date_patterns: bool = False
    has_bridge_patterns: bool = False
    has_staging_patterns: bool = False
    has_aggregate_patterns: bool = False
    
    # Column analysis
    has_numeric_measures: bool = False
    measure_column_count: int = 0
    has_date_columns: bool = False
    date_column_count: int = 0
    has_surrogate_key: bool = False
    
    # SCD indicators
    has_effective_date: bool = False
    has_end_date: bool = False
    has_current_flag: bool = False
    has_version_column: bool = False
    has_previous_value_columns: bool = False
    
    # Cardinality & relationships
    row_count: int = 0
    is_high_cardinality: bool = False  # > 10,000 rows
    is_low_cardinality: bool = False   # < 100 rows
    column_count: int = 0
    incoming_fk_count: int = 0  # Tables pointing TO this table
    outgoing_fk_count: int = 0  # This table pointing to others
    
    # Key structure
    has_composite_pk: bool = False
    pk_column_count: int = 0
    fk_column_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            'has_fact_prefix': self.has_fact_prefix,
            'has_fact_suffix': self.has_fact_suffix,
            'has_dimension_prefix': self.has_dimension_prefix,
            'has_dimension_suffix': self.has_dimension_suffix,
            'has_date_patterns': self.has_date_patterns,
            'has_bridge_patterns': self.has_bridge_patterns,
            'has_staging_patterns': self.has_staging_patterns,
            'has_aggregate_patterns': self.has_aggregate_patterns,
            'has_numeric_measures': self.has_numeric_measures,
            'measure_column_count': self.measure_column_count,
            'has_date_columns': self.has_date_columns,
            'date_column_count': self.date_column_count,
            'has_surrogate_key': self.has_surrogate_key,
            'has_effective_date': self.has_effective_date,
            'has_end_date': self.has_end_date,
            'has_current_flag': self.has_current_flag,
            'has_version_column': self.has_version_column,
            'has_previous_value_columns': self.has_previous_value_columns,
            'row_count': self.row_count,
            'is_high_cardinality': self.is_high_cardinality,
            'is_low_cardinality': self.is_low_cardinality,
            'column_count': self.column_count,
            'incoming_fk_count': self.incoming_fk_count,
            'outgoing_fk_count': self.outgoing_fk_count,
            'has_composite_pk': self.has_composite_pk,
            'pk_column_count': self.pk_column_count,
            'fk_column_count': self.fk_column_count,
        }


@dataclass
class ClassificationResult:
    """Result of table classification."""
    classification: str
    confidence: float
    method: str  # 'pattern', 'heuristic', 'ai', 'manual'
    reasoning: str
    signals: ClassificationSignals
    alternative_classifications: List[Tuple[str, float]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'classification': self.classification,
            'confidence': self.confidence,
            'method': self.method,
            'reasoning': self.reasoning,
            'signals': self.signals.to_dict(),
            'alternatives': [
                {'classification': c, 'confidence': conf}
                for c, conf in self.alternative_classifications
            ],
        }


class TableClassifier:
    """
    Intelligent table classification engine.
    
    Uses multiple strategies:
    1. Pattern matching on table/column names
    2. Heuristic rules based on schema structure
    3. AI-powered classification for ambiguous cases
    """
    
    def __init__(self, datastore_id: str = None):
        self.datastore_id = datastore_id
        self._llm_manager = None
    
    @property
    def llm_manager(self):
        """Lazy load LLM manager."""
        if self._llm_manager is None:
            try:
                from localdbai.ingest.services.agents.llm_providers import get_llm_manager
                self._llm_manager = get_llm_manager()
            except Exception as e:
                logger.warning(f"LLM manager not available: {e}")
        return self._llm_manager
    
    def classify(
        self,
        table_name: str,
        columns: List[Dict[str, Any]],
        row_count: int = 0,
        relationships: List[Dict] = None,
        use_ai: bool = True
    ) -> ClassificationResult:
        """
        Classify a table based on its structure and patterns.
        
        Args:
            table_name: Name of the table
            columns: List of column info dicts with keys: name, data_type, is_primary_key, is_nullable
            row_count: Number of rows in the table
            relationships: List of relationships involving this table
            use_ai: Whether to use AI for ambiguous cases
            
        Returns:
            ClassificationResult with classification and confidence
        """
        # 1. Collect signals from table structure
        signals = self._collect_signals(table_name, columns, row_count, relationships or [])
        
        # 2. Try pattern-based classification first
        pattern_result = self._classify_by_patterns(table_name, signals)
        if pattern_result and pattern_result.confidence >= 0.8:
            return pattern_result
        
        # 3. Apply heuristic rules
        heuristic_result = self._classify_by_heuristics(table_name, columns, signals)
        
        # 4. If still ambiguous and AI is enabled, use LLM
        if use_ai and heuristic_result.confidence < 0.7 and self.llm_manager:
            ai_result = self._classify_by_ai(table_name, columns, signals)
            if ai_result and ai_result.confidence > heuristic_result.confidence:
                return ai_result
        
        # 5. Return best result
        if pattern_result and pattern_result.confidence > heuristic_result.confidence:
            return pattern_result
        return heuristic_result
    
    def classify_all(
        self,
        tables: List[Dict[str, Any]],
        relationships: List[Dict] = None,
        use_ai: bool = True
    ) -> Dict[str, ClassificationResult]:
        """
        Classify multiple tables, using cross-table analysis.
        
        Args:
            tables: List of table info dicts
            relationships: All relationships between tables
            use_ai: Whether to use AI
            
        Returns:
            Dict mapping table names to classification results
        """
        results = {}
        relationships = relationships or []
        
        # First pass: collect all signals
        all_signals = {}
        for table in tables:
            table_name = table.get('name', '')
            columns = table.get('columns', [])
            row_count = table.get('row_count', 0)
            
            # Get relationships for this table
            table_rels = [
                r for r in relationships
                if r.get('from_table') == table_name or r.get('to_table') == table_name
            ]
            
            signals = self._collect_signals(table_name, columns, row_count, table_rels)
            all_signals[table_name] = signals
        
        # Calculate incoming/outgoing FK counts across all tables
        for rel in relationships:
            from_table = rel.get('from_table', '')
            to_table = rel.get('to_table', '')
            if from_table in all_signals:
                all_signals[from_table].outgoing_fk_count += 1
            if to_table in all_signals:
                all_signals[to_table].incoming_fk_count += 1
        
        # Second pass: classify each table
        for table in tables:
            table_name = table.get('name', '')
            columns = table.get('columns', [])
            row_count = table.get('row_count', 0)
            signals = all_signals[table_name]
            
            result = self.classify(
                table_name, columns, row_count,
                [r for r in relationships if r.get('from_table') == table_name or r.get('to_table') == table_name],
                use_ai
            )
            results[table_name] = result
        
        return results
    
    def _collect_signals(
        self,
        table_name: str,
        columns: List[Dict],
        row_count: int,
        relationships: List[Dict]
    ) -> ClassificationSignals:
        """Collect classification signals from table structure."""
        signals = ClassificationSignals()
        name_lower = table_name.lower()
        
        # Table name pattern matching
        for pattern_type, patterns in CLASSIFICATION_PATTERNS.items():
            if any(name_lower.startswith(p) for p in patterns['prefixes']):
                setattr(signals, f'has_{pattern_type}_prefix', True)
            if any(name_lower.endswith(s) for s in patterns['suffixes']):
                setattr(signals, f'has_{pattern_type}_suffix', True)
            if any(c in name_lower for c in patterns['contains']):
                if pattern_type == 'fact':
                    signals.has_fact_prefix = True  # Use prefix as indicator
                elif pattern_type == 'date':
                    signals.has_date_patterns = True
        
        # Check for date patterns specifically
        if any(d in name_lower for d in ['date', 'calendar', 'time', 'period']):
            signals.has_date_patterns = True
        
        # Check for bridge patterns
        if any(b in name_lower for b in ['bridge', 'link', 'junction', 'xref', 'mapping']):
            signals.has_bridge_patterns = True
        
        # Analyze columns
        signals.column_count = len(columns)
        pk_count = 0
        fk_count = 0
        
        for col in columns:
            col_name = col.get('name', '').lower()
            col_type = col.get('data_type', '').lower()
            is_pk = col.get('is_primary_key', False)
            
            if is_pk:
                pk_count += 1
            
            # Check for FK-like columns
            if col_name.endswith('_id') and col_name != 'id':
                fk_count += 1
            
            # Check for measure columns (numeric with measure-like names)
            is_numeric = any(t in col_type for t in ['int', 'float', 'decimal', 'numeric', 'real', 'money'])
            if is_numeric and any(m in col_name for m in MEASURE_PATTERNS):
                signals.has_numeric_measures = True
                signals.measure_column_count += 1
            
            # Check for date columns
            is_date = any(t in col_type for t in ['date', 'time', 'timestamp'])
            if is_date or any(d in col_name for d in DATE_COLUMN_PATTERNS):
                signals.has_date_columns = True
                signals.date_column_count += 1
            
            # Check for surrogate key (single int PK named 'id' or similar)
            if is_pk and col_name in ['id', f'{table_name.lower()}_id'] and 'int' in col_type:
                signals.has_surrogate_key = True
            
            # SCD column detection
            if any(p in col_name for p in SCD_COLUMN_PATTERNS['effective_date']):
                signals.has_effective_date = True
            if any(p in col_name for p in SCD_COLUMN_PATTERNS['end_date']):
                signals.has_end_date = True
            if any(p in col_name for p in SCD_COLUMN_PATTERNS['current_flag']):
                signals.has_current_flag = True
            if any(p in col_name for p in SCD_COLUMN_PATTERNS['version']):
                signals.has_version_column = True
            if any(col_name.startswith(p) for p in SCD_COLUMN_PATTERNS['previous_value']):
                signals.has_previous_value_columns = True
        
        # Set key-related signals
        signals.pk_column_count = pk_count
        signals.fk_column_count = fk_count
        signals.has_composite_pk = pk_count > 1
        
        # Cardinality
        signals.row_count = row_count
        signals.is_high_cardinality = row_count > 10000
        signals.is_low_cardinality = row_count < 100 and row_count > 0
        
        # Relationship counts (will be updated in classify_all)
        signals.incoming_fk_count = sum(1 for r in relationships if r.get('to_table') == table_name)
        signals.outgoing_fk_count = sum(1 for r in relationships if r.get('from_table') == table_name)
        
        return signals
    
    def _classify_by_patterns(
        self,
        table_name: str,
        signals: ClassificationSignals
    ) -> Optional[ClassificationResult]:
        """Classify based on naming patterns."""
        
        # Strong pattern matches
        if signals.has_fact_prefix or signals.has_fact_suffix:
            return ClassificationResult(
                classification='fact',
                confidence=0.9,
                method='pattern',
                reasoning=f"Table name '{table_name}' matches fact table naming pattern",
                signals=signals
            )
        
        if signals.has_date_patterns:
            return ClassificationResult(
                classification='date',
                confidence=0.9,
                method='pattern',
                reasoning=f"Table name '{table_name}' matches date dimension naming pattern",
                signals=signals
            )
        
        if signals.has_dimension_prefix or signals.has_dimension_suffix:
            return ClassificationResult(
                classification='dimension',
                confidence=0.85,
                method='pattern',
                reasoning=f"Table name '{table_name}' matches dimension table naming pattern",
                signals=signals
            )
        
        if signals.has_bridge_patterns:
            return ClassificationResult(
                classification='bridge',
                confidence=0.9,
                method='pattern',
                reasoning=f"Table name '{table_name}' matches bridge/junction table naming pattern",
                signals=signals
            )
        
        if signals.has_staging_patterns:
            return ClassificationResult(
                classification='staging',
                confidence=0.9,
                method='pattern',
                reasoning=f"Table name '{table_name}' matches staging table naming pattern",
                signals=signals
            )
        
        if signals.has_aggregate_patterns:
            return ClassificationResult(
                classification='aggregate',
                confidence=0.85,
                method='pattern',
                reasoning=f"Table name '{table_name}' matches aggregate table naming pattern",
                signals=signals
            )
        
        return None
    
    def _classify_by_heuristics(
        self,
        table_name: str,
        columns: List[Dict],
        signals: ClassificationSignals
    ) -> ClassificationResult:
        """Classify based on heuristic rules."""
        
        classification = 'unknown'
        confidence = 0.5
        reasoning_parts = []
        alternatives = []
        
        # SCD Detection (highest priority for dimension variants)
        if signals.has_effective_date and signals.has_end_date:
            if signals.has_current_flag:
                classification = 'scd_type_2'
                confidence = 0.85
                reasoning_parts.append("Has effective_date, end_date, and current_flag columns (SCD Type 2)")
            else:
                classification = 'scd_type_2'
                confidence = 0.75
                reasoning_parts.append("Has effective_date and end_date columns (likely SCD Type 2)")
        elif signals.has_previous_value_columns and signals.has_current_flag:
            classification = 'scd_type_3'
            confidence = 0.8
            reasoning_parts.append("Has previous value columns (SCD Type 3)")
        
        # If not SCD, continue with other heuristics
        if classification == 'unknown':
            
            # Fact table indicators
            fact_score = 0
            if signals.has_numeric_measures:
                fact_score += 0.3
                reasoning_parts.append(f"Has {signals.measure_column_count} measure columns")
            if signals.outgoing_fk_count >= 2:
                fact_score += 0.25
                reasoning_parts.append(f"References {signals.outgoing_fk_count} other tables (FK relationships)")
            if signals.is_high_cardinality:
                fact_score += 0.15
                reasoning_parts.append(f"High cardinality ({signals.row_count} rows)")
            if signals.has_date_columns:
                fact_score += 0.1
                reasoning_parts.append("Has date columns (transaction dates)")
            
            # Dimension table indicators
            dim_score = 0
            if signals.incoming_fk_count >= 1:
                dim_score += 0.3
                reasoning_parts.append(f"Referenced by {signals.incoming_fk_count} other tables")
            if signals.has_surrogate_key:
                dim_score += 0.2
                reasoning_parts.append("Has surrogate key")
            if signals.is_low_cardinality or (signals.row_count < 10000 and signals.row_count > 0):
                dim_score += 0.15
                reasoning_parts.append(f"Lower cardinality ({signals.row_count} rows)")
            if not signals.has_numeric_measures or signals.measure_column_count < 2:
                dim_score += 0.1
                reasoning_parts.append("Few or no measure columns")
            
            # Bridge table indicators
            bridge_score = 0
            if signals.has_composite_pk:
                bridge_score += 0.4
                reasoning_parts.append("Has composite primary key")
            if signals.fk_column_count >= 2 and signals.column_count <= 4:
                bridge_score += 0.3
                reasoning_parts.append("Mostly FK columns (junction pattern)")
            if signals.outgoing_fk_count >= 2 and not signals.has_numeric_measures:
                bridge_score += 0.2
                reasoning_parts.append("Links multiple tables without measures")
            
            # Junk dimension indicators
            junk_score = 0
            if signals.is_low_cardinality and signals.column_count <= 10:
                junk_score += 0.3
            if not signals.has_numeric_measures and not signals.has_date_columns:
                junk_score += 0.2
            
            # Determine classification based on scores
            scores = {
                'fact': fact_score,
                'dimension': dim_score,
                'bridge': bridge_score,
                'junk_dimension': junk_score,
            }
            
            # Sort scores
            sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            best_type, best_score = sorted_scores[0]
            
            if best_score >= 0.4:
                classification = best_type
                confidence = min(0.85, 0.5 + best_score)
            else:
                # Default to dimension for small tables, fact for large
                if signals.is_high_cardinality:
                    classification = 'fact'
                    confidence = 0.5
                    reasoning_parts.append("Defaulting to fact based on high cardinality")
                else:
                    classification = 'dimension'
                    confidence = 0.5
                    reasoning_parts.append("Defaulting to dimension (standard lookup table)")
            
            # Add alternatives
            for cls, score in sorted_scores[1:3]:
                if score >= 0.3:
                    alternatives.append((cls, 0.5 + score * 0.5))
        
        reasoning = "; ".join(reasoning_parts) if reasoning_parts else f"Classified as {classification}"
        
        return ClassificationResult(
            classification=classification,
            confidence=confidence,
            method='heuristic',
            reasoning=reasoning,
            signals=signals,
            alternative_classifications=alternatives
        )
    
    def _classify_by_ai(
        self,
        table_name: str,
        columns: List[Dict],
        signals: ClassificationSignals
    ) -> Optional[ClassificationResult]:
        """Use AI to classify ambiguous tables."""
        if not self.llm_manager:
            return None
        
        # Build column info for prompt
        col_info = "\n".join([
            f"  - {c.get('name')} ({c.get('data_type')})"
            for c in columns[:20]  # Limit to 20 columns
        ])
        
        prompt = f"""Classify this database table into one of these categories:
- fact: Transaction/event table with measures (amounts, quantities, etc.)
- dimension: Descriptive lookup table (customers, products, locations, etc.)
- date: Calendar/time dimension
- bridge: Many-to-many junction table
- scd_type_1: Slowly Changing Dimension (overwrite, no history)
- scd_type_2: Slowly Changing Dimension (full history with effective dates)
- scd_type_3: Slowly Changing Dimension (previous + current value)
- junk_dimension: Combined low-cardinality flags
- aggregate: Pre-aggregated summary table
- staging: ETL staging/temporary table
- lookup: Simple code-to-description table

TABLE: {table_name}
COLUMNS:
{col_info}

ROW COUNT: {signals.row_count}
FOREIGN KEYS POINTING OUT: {signals.outgoing_fk_count}
FOREIGN KEYS POINTING IN: {signals.incoming_fk_count}

Respond with JSON only:
{{"classification": "type_here", "confidence": 0.0-1.0, "reasoning": "brief explanation"}}
"""
        
        try:
            from localdbai.ingest.services.agents.llm_providers import Message, MessageRole, LLMConfig
            
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a data modeling expert. Classify tables accurately."),
                Message(role=MessageRole.USER, content=prompt),
            ]
            
            response = self.llm_manager.chat(
                messages,
                config=LLMConfig(temperature=0.1, max_tokens=200),
                fallback=True,
            )
            
            result = response.to_json()
            
            return ClassificationResult(
                classification=result.get('classification', 'unknown'),
                confidence=result.get('confidence', 0.7),
                method='ai',
                reasoning=result.get('reasoning', 'AI classification'),
                signals=signals
            )
            
        except Exception as e:
            logger.exception("AI classification failed")
            return None
    
    def detect_scd_type(
        self,
        table_name: str,
        columns: List[Dict]
    ) -> Optional[str]:
        """
        Specifically detect SCD type for a dimension table.
        
        Returns:
            SCD type string or None if not detected as SCD
        """
        col_names = [c.get('name', '').lower() for c in columns]
        
        has_effective = any(
            any(p in name for p in SCD_COLUMN_PATTERNS['effective_date'])
            for name in col_names
        )
        has_end = any(
            any(p in name for p in SCD_COLUMN_PATTERNS['end_date'])
            for name in col_names
        )
        has_current = any(
            any(p in name for p in SCD_COLUMN_PATTERNS['current_flag'])
            for name in col_names
        )
        has_version = any(
            any(p in name for p in SCD_COLUMN_PATTERNS['version'])
            for name in col_names
        )
        has_previous = any(
            any(name.startswith(p) for p in SCD_COLUMN_PATTERNS['previous_value'])
            for name in col_names
        )
        
        # SCD Type 6: Hybrid (has all: effective dates, current flag, and previous values)
        if has_effective and has_end and has_current and has_previous:
            return 'scd_type_6'
        
        # SCD Type 2: Full history with effective dates
        if has_effective and has_end:
            return 'scd_type_2'
        
        # SCD Type 3: Previous + current value
        if has_previous:
            return 'scd_type_3'
        
        # SCD Type 1: No history tracking columns detected
        # (Can't reliably detect Type 1 as it has no special columns)
        
        return None
