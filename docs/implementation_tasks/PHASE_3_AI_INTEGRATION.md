# Phase 3: AI Integration
**Duration:** Weeks 5-6  
**Status:** ⚪ Not Started

---

## Overview
Integrate AI-powered features including schema analysis, natural language querying, and anomaly detection using Gemini API.

---

## Tasks Breakdown

### Task 3.1: Schema Analyzer Agent
**Priority:** High | **Effort:** 3 days

**File:** `localdbai/ingest/services/agents/schema_agent.py` (NEW)

**Sub-tasks:**
- [ ] 3.1.1 Create SchemaAnalyzerAgent class
- [ ] 3.1.2 Build schema analysis prompt template
- [ ] 3.1.3 Implement star/snowflake schema assessment
- [ ] 3.1.4 Add missing relationship detection
- [ ] 3.1.5 Implement anti-pattern detection
- [ ] 3.1.6 Add optimization recommendations

---

### Task 3.2: Relationship Recommender Agent
**Priority:** High | **Effort:** 2 days

**File:** `localdbai/ingest/services/agents/relationship_agent.py` (NEW)

**Sub-tasks:**
- [ ] 3.2.1 Create RelationshipRecommenderAgent class
- [ ] 3.2.2 Implement ML-based relationship suggestions
- [ ] 3.2.3 Add learning from user confirmations/rejections
- [ ] 3.2.4 Semantic similarity using embeddings
- [ ] 3.2.5 Confidence scoring for suggestions

---

### Task 3.3: Natural Language Query Agent
**Priority:** High | **Effort:** 3 days

**File:** `localdbai/ingest/services/agents/nl_query_agent.py` (NEW)

**Sub-tasks:**
- [ ] 3.3.1 Create NLQueryAgent class
- [ ] 3.3.2 Build query understanding prompt
- [ ] 3.3.3 Implement query type classification
- [ ] 3.3.4 Add entity extraction (tables, columns, relationships)
- [ ] 3.3.5 Generate visual highlighting instructions
- [ ] 3.3.6 Add follow-up query suggestions

**Example Queries:**
- "Show me all tables related to customers"
- "What's the path between orders and products?"
- "Which tables have data quality issues?"

---

### Task 3.4: Anomaly Detection Agent
**Priority:** Medium | **Effort:** 2 days

**File:** `localdbai/ingest/services/agents/anomaly_agent.py` (NEW)

**Sub-tasks:**
- [ ] 3.4.1 Create AnomalyDetector class
- [ ] 3.4.2 Detect orphan records (FK without PK match)
- [ ] 3.4.3 Find broken relationships
- [ ] 3.4.4 Detect duplicate relationship paths
- [ ] 3.4.5 Spot unusual cardinality patterns
- [ ] 3.4.6 Detect schema drift over time

---

### Task 3.5: AI API Endpoints
**Priority:** High | **Effort:** 2 days

**File:** `localdbai/ingest/services/data_modeling/api_views.py`

**Sub-tasks:**
- [ ] 3.5.1 POST /api/modeling/{id}/ai/analyze/
- [ ] 3.5.2 POST /api/modeling/{id}/ai/suggest-relationships/
- [ ] 3.5.3 POST /api/modeling/{id}/ai/query/
- [ ] 3.5.4 GET /api/modeling/{id}/ai/anomalies/

---

### Task 3.6: AI Results UI
**Priority:** Medium | **Effort:** 2 days

**File:** `templates/ingest/data_modeling.html`

**Sub-tasks:**
- [ ] 3.6.1 AI suggestions panel in right sidebar
- [ ] 3.6.2 Accept/reject suggestion buttons
- [ ] 3.6.3 Natural language query input box
- [ ] 3.6.4 Query results display
- [ ] 3.6.5 Anomaly warnings notification

---

## Acceptance Criteria

1. ✅ Schema analysis returns actionable recommendations
2. ✅ NL queries correctly identify entities
3. ✅ Anomaly detection finds >90% of issues
4. ✅ Suggestions can be accepted/rejected
5. ✅ Query response time < 5 seconds

---

## Dependencies

- Phase 1 & 2 completed
- Gemini API key configured
- Existing llm_client.py infrastructure
