# LlamaIndex Integration Guide

This document provides comprehensive documentation for the LlamaIndex integration in LocalDB AI.

## Table of Contents

1. [Overview](#overview)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Features](#features)
5. [API Endpoints](#api-endpoints)
6. [Usage Examples](#usage-examples)
7. [Architecture](#architecture)
8. [Troubleshooting](#troubleshooting)

---

## Overview

LlamaIndex is a powerful data framework for LLM-based applications. This integration adds advanced AI capabilities to LocalDB AI:

| Feature | Description |
|---------|-------------|
| **Text-to-SQL** | Convert natural language questions to SQL queries |
| **Schema Search** | Semantic search over database schemas |
| **SQL Agent** | Multi-step reasoning for complex queries |
| **Hybrid Queries** | Combine schema understanding with SQL execution |
| **Response Caching** | Fast repeat queries with intelligent caching |

### Comparison with Existing Gemini Integration

| Aspect | Gemini (Existing) | LlamaIndex (New) |
|--------|-------------------|------------------|
| SQL Generation | Custom prompt engineering | Built-in NLSQLTableQueryEngine |
| Schema Discovery | Manual context building | Automatic via SQLDatabase |
| Multi-step Queries | Limited | Full agent support |
| Semantic Search | Via ChromaDB | Built-in VectorStoreIndex |
| Caching | Redis-based | Multi-level caching |

---

## Installation

### 1. Install Dependencies

```bash
pip install llama-index>=0.10.0
pip install llama-index-core>=0.10.0
pip install llama-index-llms-gemini>=0.1.0
pip install llama-index-embeddings-huggingface>=0.1.0
pip install llama-index-vector-stores-chroma>=0.1.0
pip install sqlalchemy>=2.0.0
```

Or install all at once:

```bash
pip install -r requirements.txt
```

### 2. Verify Installation

```bash
python -c "from llama_index.core import VectorStoreIndex; print('LlamaIndex installed successfully!')"
```

### 3. Check API Status

Start the Django server and visit:
```
GET http://localhost:8000/api/llamaindex/status/
```

Response:
```json
{
  "available": true,
  "llamaindex_available": true,
  "gemini_available": true,
  "embeddings_available": true,
  "chroma_available": true,
  "sqlalchemy_available": true,
  "llm_configured": true,
  "embed_model_configured": true,
  "cached_engines": 0,
  "cached_indexes": 0,
  "enabled": true
}
```

---

## Configuration

Add these settings to your `.env` file:

```env
# Enable/disable LlamaIndex integration
LLAMAINDEX_ENABLED=True

# LLM Model for LlamaIndex (uses Gemini)
LLAMAINDEX_MODEL_NAME=models/gemini-2.0-flash

# Embedding model for vector search
LLAMAINDEX_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2

# Chunk settings for document processing
LLAMAINDEX_CHUNK_SIZE=512
LLAMAINDEX_CHUNK_OVERLAP=50

# Cache TTL for query results (seconds)
LLAMAINDEX_CACHE_TTL=600
```

---

## Features

### 1. 🔥 Text-to-SQL Query Engine

Converts natural language questions directly to SQL queries using LlamaIndex's `NLSQLTableQueryEngine`.

**How it works:**
1. Automatically discovers table schemas
2. Generates optimal SQL from natural language
3. Executes and explains results

**Example:**
```python
from localdbai.ingest.services.llamaindex_service import llamaindex_service

result = llamaindex_service.query_text_to_sql(
    datastore,
    "What are the top 5 customers by total orders?"
)

print(result.answer)
print(f"SQL: {result.sql_query}")
```

### 2. 📊 Vector Index for Schema Search

Creates semantic embeddings of your database schema for intelligent table/column discovery.

**Indexed content:**
- Table names and descriptions
- Column names and data types
- Row counts and metadata
- Relationships between tables

**Example:**
```python
results = llamaindex_service.search_schema(
    datastore,
    "customer orders and payment information"
)

for r in results:
    print(f"Table: {r.table_name}, Column: {r.column_name}, Score: {r.relevance_score}")
```

### 3. 🤖 SQL Agent

An autonomous agent that can break down complex questions into multiple SQL operations.

**Capabilities:**
- Multi-step reasoning
- Self-correction on errors
- Chain multiple queries
- Synthesize comprehensive answers

**Example:**
```python
result = llamaindex_service.agent_query(
    datastore,
    "Analyze sales trends and identify the top performing categories"
)
```

### 4. 📚 Hybrid Document + SQL Queries

Combines schema understanding with SQL execution for context-aware queries.

**Process:**
1. Search schema index for relevant context
2. Use context to guide SQL generation
3. Execute SQL with enhanced understanding
4. Synthesize comprehensive response

**Example:**
```python
result = llamaindex_service.hybrid_query(
    datastore,
    "Compare customer behavior across different product categories"
)
```

### 5. ⚡ Response Caching

Multi-level caching for fast repeat queries:
- Query engine cache
- Schema index cache  
- Query result cache (Redis-backed)

---

## API Endpoints

### Status Check

```
GET /api/llamaindex/status/
```

Returns availability status of all LlamaIndex components.

### Unified Query (Auto-Select)

```
POST /api/datastores/{id}/llamaindex/query/
Content-Type: application/json

{
  "question": "What are the top 10 customers by order total?",
  "query_type": "auto",  // auto, text_to_sql, agent, hybrid, schema_search
  "use_cache": true
}
```

### Text-to-SQL

```
POST /api/datastores/{id}/llamaindex/text-to-sql/
Content-Type: application/json

{
  "question": "Show me all orders from last month",
  "use_cache": true
}
```

### Schema Search

```
GET /api/datastores/{id}/llamaindex/schema-search/?query=customer+orders&top_k=5
```

### Agent Query

```
POST /api/datastores/{id}/llamaindex/agent/
Content-Type: application/json

{
  "question": "Analyze sales trends and identify top performing categories"
}
```

### Hybrid Query

```
POST /api/datastores/{id}/llamaindex/hybrid/
Content-Type: application/json

{
  "question": "Compare customer behavior across product categories"
}
```

### Cache Management

```
POST /api/datastores/{id}/llamaindex/clear-cache/
```

### Build Index

```
POST /api/datastores/{id}/llamaindex/build-index/
```

---

## Usage Examples

### Python Client Example

```python
import requests

BASE_URL = "http://localhost:8000/api"
DATASTORE_ID = "your-datastore-uuid"

# 1. Check LlamaIndex status
response = requests.get(f"{BASE_URL}/llamaindex/status/")
print(response.json())

# 2. Text-to-SQL query
response = requests.post(
    f"{BASE_URL}/datastores/{DATASTORE_ID}/llamaindex/text-to-sql/",
    json={"question": "What are the top 5 products by sales?"}
)
result = response.json()
print(f"Answer: {result['answer']}")
print(f"SQL: {result['sql_query']}")

# 3. Schema search
response = requests.get(
    f"{BASE_URL}/datastores/{DATASTORE_ID}/llamaindex/schema-search/",
    params={"query": "customer information", "top_k": 5}
)
for item in response.json()['results']:
    print(f"Table: {item['table_name']}, Score: {item['relevance_score']}")

# 4. Agent query for complex analysis
response = requests.post(
    f"{BASE_URL}/datastores/{DATASTORE_ID}/llamaindex/agent/",
    json={"question": "Analyze the relationship between customer demographics and purchase patterns"}
)
print(response.json()['answer'])
```

### JavaScript/Fetch Example

```javascript
const BASE_URL = 'http://localhost:8000/api';
const DATASTORE_ID = 'your-datastore-uuid';

// Text-to-SQL query
async function queryDatabase(question) {
  const response = await fetch(
    `${BASE_URL}/datastores/${DATASTORE_ID}/llamaindex/query/`,
    {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        question: question,
        query_type: 'auto'
      })
    }
  );
  return response.json();
}

// Usage
const result = await queryDatabase('What are the top 10 customers?');
console.log(result.answer);
console.log(result.sql_query);
```

### cURL Examples

```bash
# Check status
curl http://localhost:8000/api/llamaindex/status/

# Text-to-SQL query
curl -X POST http://localhost:8000/api/datastores/{id}/llamaindex/text-to-sql/ \
  -H "Content-Type: application/json" \
  -d '{"question": "Show all products with price > 100"}'

# Schema search
curl "http://localhost:8000/api/datastores/{id}/llamaindex/schema-search/?query=customer+orders&top_k=5"

# Build index
curl -X POST http://localhost:8000/api/datastores/{id}/llamaindex/build-index/
```

---

## Architecture

### Service Layer

```
localdbai/ingest/services/
├── llamaindex_service.py    # Main LlamaIndex integration
├── llm_client.py            # Existing Gemini client
├── embedding.py             # Existing ChromaDB embeddings
└── operations.py            # Query operations (uses both)
```

### Component Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    LlamaIndexService                         │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ Text-to-SQL │  │Schema Index │  │  SQL Agent  │         │
│  │   Engine    │  │  (Vector)   │  │             │         │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘         │
│         │                │                │                 │
│         └────────────────┼────────────────┘                 │
│                          │                                   │
│                  ┌───────▼───────┐                          │
│                  │  SQLDatabase  │                          │
│                  │  (SQLAlchemy) │                          │
│                  └───────┬───────┘                          │
│                          │                                   │
│         ┌────────────────┼────────────────┐                 │
│         │                │                │                 │
│    ┌────▼────┐    ┌──────▼──────┐   ┌────▼────┐            │
│    │ SQLite  │    │   MySQL     │   │ Postgres│            │
│    └─────────┘    └─────────────┘   └─────────┘            │
└─────────────────────────────────────────────────────────────┘
```

### Caching Strategy

```
Request → Check Query Cache (Redis) → Cache Hit? → Return cached result
                   │
                   ↓ Cache Miss
         Check Engine Cache (Memory) → Exists? → Use cached engine
                   │
                   ↓ No cached engine
         Create new engine → Execute query → Cache result → Return
```

---

## Troubleshooting

### Common Issues

#### 1. "LlamaIndex is not available"

**Solution:** Install the required packages:
```bash
pip install llama-index llama-index-llms-gemini llama-index-embeddings-huggingface sqlalchemy
```

#### 2. "Gemini API key not configured"

**Solution:** Add your API key to `.env`:
```env
GEMINI_API_KEY=your-api-key-here
```

#### 3. "SQLDatabase creation failed"

**Solution:** Ensure SQLAlchemy is installed:
```bash
pip install sqlalchemy>=2.0.0
```

#### 4. "Schema index is empty"

**Solution:** Make sure the datastore has tables:
1. Upload a database file or connect to an online database
2. Call the build-index endpoint:
   ```
   POST /api/datastores/{id}/llamaindex/build-index/
   ```

#### 5. Slow first query

**Expected behavior:** The first query takes longer as it:
1. Creates the SQL engine
2. Builds schema index
3. Loads embedding model

Subsequent queries use cached components and are much faster.

### Debugging

Enable detailed logging:

```python
import logging
logging.getLogger('localdbai.ingest.services.llamaindex_service').setLevel(logging.DEBUG)
```

Check logs for:
- ✅ Component availability
- ✅ Engine creation success
- ✅ Cache hits/misses
- ❌ Error details

---

## Best Practices

### 1. Query Type Selection

| Question Type | Recommended Query Type |
|--------------|------------------------|
| Simple data retrieval | `text_to_sql` |
| Schema exploration | `schema_search` |
| Complex analysis | `agent` or `hybrid` |
| Unknown complexity | `auto` |

### 2. Caching Strategy

- Enable caching for repeat queries
- Clear cache after schema changes
- Build index after adding new tables

### 3. Performance Optimization

- Use `top_k=3-5` for schema search
- Build index once after datastore setup
- Use specific query types instead of `auto` for known patterns

---

## Comparison: LlamaIndex vs Direct Gemini

### When to Use LlamaIndex

- Complex multi-table queries
- Schema exploration needs
- Semantic understanding required
- Multi-step reasoning

### When to Use Direct Gemini

- Simple, known query patterns
- Custom prompt engineering needed
- Maximum control over SQL generation
- Cross-database operations

Both systems work alongside each other - use the best tool for each job!

---

## Version Information

- LlamaIndex: >= 0.10.0
- llama-index-llms-gemini: >= 0.1.0
- llama-index-embeddings-huggingface: >= 0.1.0
- SQLAlchemy: >= 2.0.0

---

*Last updated: December 2024*
