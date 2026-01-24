# 📊 Database Insight Assistant - Complete Project Documentation

**Version:** 5.0 (Multi-Agent System + Power BI-like Dashboard Engine + Multi-LLM)  
**Last Updated:** January 16, 2026  
**Project Type:** Django-based AI-Powered Database Analytics Platform

---

## 🎯 Project Overview

**Database Insight Assistant** is a local-first, AI-powered database explorer that combines natural language processing with advanced data analytics. Users can upload databases (SQLite, CSV, JSON, XML, SQL files) or connect to online databases (PostgreSQL, MySQL, SQL Server), ask questions in plain English, and receive intelligent insights powered by a sophisticated Multi-Agent AI system.

### Core Value Proposition
- **Multi-Agent AI Orchestration**: Intelligent routing of tasks between specialized SQL, Analyst, Reporter, and Monitor agents
- **Multi-LLM Provider System**: Supports Gemini, Groq, HuggingFace, and OpenRouter with automatic failover
- **Power BI-like Dashboard Engine**: AI-powered dashboard generation with DAX-like measures and time intelligence
- **Zero Cloud Dependencies**: All data stays local; only AI queries use external LLM services
- **Natural Language Interface**: Ask questions like "Show top 10 customers by revenue" or "Create a sales dashboard"
- **Online Database Support**: Connect to PostgreSQL, MySQL, SQL Server via connection strings
- **Automated Data Quality Assessment**: Built-in data profiling and health scoring
- **Background Processing**: Celery-powered async operations with real-time progress tracking

--- 

## 🏗️ Current Architecture

### Technology Stack

#### Backend
| Component | Technology |
|-----------|------------|
| **Framework** | Django 4.2+ |
| **API** | Django REST Framework |
| **Database** | SQLite (app metadata) + User databases |
| **Online DBs** | PostgreSQL, MySQL, SQL Server |
| **Vector DB** | Qdrant (high-performance vector search) |
| **Caching** | Redis (256MB LRU cache) |
| **Background Tasks** | Celery + Flower |
| **Server** | Gunicorn (thread-based) |

#### AI/ML Stack
| Component | Technology |
|-----------|------------|
| **Multi-Agent System** | Custom orchestrator with 4 specialized agents |
| **LLM Providers** | Gemini 2.5, Groq, HuggingFace (DeepSeek), OpenRouter (Nemotron) |
| **Embeddings** | Sentence Transformers (all-MiniLM-L6-v2) |
| **Vector Search** | Qdrant similarity search |

#### Frontend
| Component | Technology |
|-----------|------------|
| **Framework** | Vanilla JS + jQuery |
| **Styling** | TailwindCSS with Glassmorphism |
| **Charts** | Chart.js 4.x |
| **Icons** | Heroicons |
| **Data Modeling** | D3.js (force-directed graphs) |

### Project Structure

```
localdbai/
├── localdbai/                          # Django project root
│   ├── settings.py                    # Configuration (13.8KB)
│   ├── urls.py                        # URL routing
│   ├── celery.py                      # Celery configuration (4.4KB)
│   └── ingest/                        # Main application
│       ├── models.py                  # DataStore, TableProfile, OperationLog, AnalyticsDashboard (291 lines)
│       ├── api_views.py               # 77 API view classes (2010 lines, 81KB)
│       ├── api_urls.py                # 60+ API endpoints (380 lines)
│       ├── agent_views.py             # Multi-Agent API endpoints (418 lines)
│       ├── agent_urls.py              # Agent routing
│       ├── tasks.py                   # 7 Celery tasks (970 lines)
│       ├── serializers.py             # DRF serializers
│       ├── signals.py                 # Django signals for cleanup
│       └── services/                  # Business logic layer (16 core files)
│           ├── agents/                # Multi-Agent System (10 files)
│           │   ├── orchestrator.py    # Central coordinator (18.5KB)
│           │   ├── sql_agent.py       # SQL generation specialist (13KB)
│           │   ├── analyst_agent.py   # Statistical analysis (9.3KB)
│           │   ├── reporter_agent.py  # Dashboard/report generation (9.1KB)
│           │   ├── monitor_agent.py   # Data quality monitoring (8.6KB)
│           │   ├── llm_providers.py   # Multi-LLM provider system (27KB, 781 lines)
│           │   ├── memory.py          # Conversation memory (10KB)
│           │   ├── tools.py           # Agent tools (10.6KB)
│           │   └── base.py            # Base agent class (7.6KB)
│           ├── dashboard_engine/      # Power BI-like Engine (8 files)
│           │   ├── dashboard_generator.py  # AI dashboard creation (46KB)
│           │   ├── measure_engine.py       # DAX-like measures (28KB)
│           │   ├── advanced_dax_engine.py  # Advanced DAX with 40+ functions (60KB, 1502 lines)
│           │   ├── dax_api_views.py        # DAX Builder API endpoints (17KB)
│           │   ├── cache_engine.py         # VertiPaq-like caching (28KB)
│           │   ├── dashboard_file.py       # .dbia file format (19.5KB)
│           │   └── api_views.py            # Dashboard API views (23KB)
│           ├── data_modeling/         # Relationship Management (3 files)
│           │   ├── relationship_engine.py  # Relationship detection (39KB)
│           │   └── api_views.py            # Data model API views (21KB)
│           ├── operations.py          # Core orchestration (67.7KB, 1595 lines)
│           ├── llm_client.py          # Gemini client adapter (21KB)
│           ├── embedding_manager.py   # Qdrant integration (20KB)
│           ├── db_connection.py       # Online database connections (40KB)
│           ├── online_db_cache.py     # Redis mirroring (26KB)
│           ├── data_profiler.py       # Quality analysis (4.2KB)
│           ├── file_converter.py      # CSV/JSON/XML to SQLite (7.8KB)
│           ├── sandbox.py             # Safe SQL execution (7.2KB)
│           └── sqlite_inspector.py    # Schema introspection (5.1KB)
├── templates/ingest/                  # 12 HTML templates
│   ├── index.html                     # Main UI (248KB)
│   ├── advanced_dax_builder.html      # Advanced DAX Formula Builder (62KB)
│   ├── datastore_detail.html          # Table viewer & health (65KB)
│   ├── powerbi_dashboard.html         # AI Dashboard builder (73KB)
│   ├── dashboard_builder.html         # Visual dashboard editor (29KB)
│   ├── data_modeling.html             # Relationship visualization (170KB)
│   ├── data_transformation.html       # ETL tools (26KB)
│   ├── dax_measures.html              # Measure creator (30KB)
│   ├── reports.html                   # Report exporter (37KB)
│   └── powerbi_features.html          # Feature showcase (23KB)
├── docker-compose.yml                 # 5 services orchestration (197 lines)
├── Dockerfile                         # Container definition (2.2KB)
├── requirements.txt                   # 41 Python packages
└── docs/                              # Documentation (60+ files)
```

---

## 📦 Core Features (Implemented)

### 1. **Multi-Agent AI System** 🤖
The heart of the application - an intelligent orchestrator that routes queries to specialized agents.

#### Agent Types
| Agent | Responsibility | Use Cases |
|-------|---------------|-----------|
| **SQL Agent** | SQL generation & execution | "Show top 10 customers", "Count orders by month" |
| **Analyst Agent** | Statistical analysis | "Analyze correlation between X and Y", "Find outliers" |
| **Reporter Agent** | Dashboard & report creation | "Create a sales dashboard", "Generate summary report" |
| **Monitor Agent** | Data quality monitoring | "Check data health", "Detect schema changes" |

#### Orchestrator Features
- **Smart Routing**: Pattern-based + LLM-assisted query classification
- **Multi-Agent Workflows**: Complex queries span multiple agents
- **Conversation Memory**: Context preserved across chat turns
- **Provider Management**: Automatic LLM provider selection and failover

### 2. **Multi-LLM Provider System** 🌐 (Enhanced)
Unified LLM management with automatic failover across 4 providers.

#### Supported Providers
| Provider | Model | Features |
|----------|-------|----------|
| **Gemini** | gemini-2.5-pro | Primary provider, best quality |
| **Groq** | Llama 3.3 70B / GPT-OSS | Fast inference, FREE tier |
| **HuggingFace** | DeepSeek-V3.2 | Open-source models |
| **OpenRouter** | Nemotron 3 Nano | Multi-model gateway, FREE tier |

#### Provider Features
- **Automatic Failover**: If primary fails, tries backup providers
- **Lazy Initialization**: Clients initialized only when needed
- **Unified Interface**: Same API across all providers
- **Smart Routing**: Complex queries → Gemini, Simple queries → Groq
- **Streaming Support**: Real-time response streaming

### 3. **Power BI-like Dashboard Engine** 📊
Professional-grade dashboard generation inspired by Power BI.

#### Dashboard Generator (46KB)
- **AI-Powered Layout**: Natural language → complete dashboard configuration
- **Widget Types**: KPI cards, bar/line/pie/scatter charts, tables
- **Smart Column Detection**: Auto-identifies numeric, categorical, date columns
- **Template System**: Sales, Operations, Quality dashboard templates
- **Slicer/Filter Support**: Interactive cross-filtering widgets

#### DAX-like Measure Engine (28KB)
| Function Type | Examples |
|---------------|----------|
| **Aggregations** | SUM, AVG, COUNT, MIN, MAX, DISTINCTCOUNT |
| **Time Intelligence** | YoY (Year-over-Year), MoM, YTD, MTD, QTD |
| **Statistical** | STDEV, VAR, MEDIAN, PERCENTILE |
| **Conditional** | IF, SWITCH, CALCULATE with filters |

#### VertiPaq-like Cache Engine (28KB)
- In-memory DataFrame caching for fast measure evaluation
- Table-level caching with automatic invalidation
- Filter context propagation

### 4. **Advanced DAX Formula Builder** 📐
Professional DAX formula building with AI assistance and multi-LLM routing.

#### Visual Formula Editor
- **Syntax Highlighting**: Functions, tables, columns, measures color-coded
- **Autocomplete**: Context-aware suggestions for columns and functions
- **Real-time Validation**: Inline error messages with position indicators
- **Quick Insert Buttons**: One-click insertion of common functions

#### 40+ DAX Functions Supported
| Category | Functions |
|----------|-----------|
| **Aggregation** | SUM, AVERAGE, COUNT, COUNTROWS, DISTINCTCOUNT, MIN, MAX |
| **Filter** | CALCULATE, FILTER, ALL, ALLEXCEPT, RELATED, RELATEDTABLE |
| **Time Intelligence** | DATEADD, PARALLELPERIOD, SAMEPERIODLASTYEAR, DATESYTD, DATESMTD, DATESQTD, PREVIOUSYEAR, PREVIOUSMONTH |
| **Logical** | IF, SWITCH, IFERROR, ISBLANK, AND, OR, NOT |
| **Math** | DIVIDE, ABS, ROUND, FLOOR, CEILING |
| **Statistical** | STDEV, VAR, MEDIAN, PERCENTILE.INC, RANKX |

#### Time Intelligence Wizard
Interactive wizard for creating time-based calculations:
- **SAMEPERIODLASTYEAR**: Compare to same period last year
- **DATEADD**: Shift dates by any interval (Day/Month/Quarter/Year)
- **DATESYTD**: Year-to-Date cumulative calculations
- **PARALLELPERIOD**: Parallel period comparisons

#### Pre-built Measure Templates
| Template | Description |
|----------|-------------|
| Year-over-Year Growth % | Compare to same period last year |
| Month-over-Month Growth % | Monthly comparison |
| Year-to-Date Total | Running YTD cumulative |
| Market Share % | Percentage of total |
| Profit Margin % | Revenue to profit ratio |
| Running Total | Cumulative sum over time |
| Top N Rank | Ranking by measure value |
| Moving Average | Rolling average calculation |

#### Multi-LLM AI Generation
- **Smart Provider Routing**: Complex formulas → Gemini, Simple → Groq
- **Automatic Fallback**: If primary LLM fails, tries alternatives
- **Provider Status Display**: Shows which LLMs are available

### 5. **Data Modeling & Relationship Management** 🔗
Power BI-style data model with interactive visual relationship diagram.

#### Visual Relationship Diagram (D3.js)
- **Force-Directed Graph**: Interactive, draggable table nodes
- **Zoom & Pan**: Full canvas navigation
- **Visual Indicators**: Fact tables (blue), Dimension tables (teal)
- **Relationship Lines**: Solid (active) vs Dashed (inactive)

#### Relationship Types
| Cardinality | Description |
|-------------|-------------|
| **1:1** | One-to-One - Unique keys on both sides |
| **1:\*** | One-to-Many - Primary key to foreign key |
| **\*:1** | Many-to-One - Foreign key to primary key |
| **\*:\*** | Many-to-Many - Requires bridge table |

#### Cross-Filtering Direction
- **Single**: Filters flow one direction only (from → to)
- **Both**: Bidirectional filtering between tables

#### Role-Playing Dimensions
- Same dimension table used multiple times
- E.g., Date table linked to OrderDate, ShipDate, DeliveryDate
- Only one active relationship per table pair
- Inactive relationships activated via DAX USERELATIONSHIP

#### AI-Powered Detection
- **Pattern Matching**: Detects `table_id`, `fk_table` naming patterns
- **Key Analysis**: Identifies PK/FK relationships
- **Multi-LLM Semantic**: Uses Gemini/Groq for intelligent detection
- **Automatic Fallback**: Tries multiple providers for reliability

### 6. **Database Ingestion Pipeline** 📥

#### Supported Formats
| Format | Processing |
|--------|------------|
| SQLite (.db, .sqlite, .sqlite3) | Direct import |
| CSV | Pandas → SQLite conversion |
| JSON | Nested JSON flattening |
| XML | XML parsing → SQLite |
| SQL dumps | Statement execution |

#### Processing Pipeline
1. **Upload** → Checksum validation → Duplicate detection
2. **Conversion** → Non-SQLite files converted to SQLite
3. **Indexing** → Celery background task with progress tracking
4. **Embedding** → Schema indexed in Qdrant for semantic search

### 7. **Online Database Connections** 🌐

| Database | Driver | Features |
|----------|--------|----------|
| PostgreSQL | psycopg2-binary | Full schema discovery, live queries |
| MySQL | PyMySQL + cryptography | Full support with sha256/caching_sha2 auth |
| SQL Server | pyodbc | Windows/Linux ODBC support |

#### Connection Features
- Connection string testing before save
- Lazy schema loading for fast connections
- Redis-based mirror caching (100x speedup)
- Background schema scanning

### 8. **Celery Background Tasks** 📋
Comprehensive async task system with real-time progress tracking.

#### Task Categories
| Category | Tasks |
|----------|-------|
| **Indexing** | `index_datastore_task`, `index_online_datastore_task`, `reindex_datastore_task` |
| **Queries** | `execute_large_query_task` |
| **Schema** | `scan_online_schema_task` |
| **Profiling** | `profile_table_data_task` |
| **Maintenance** | `cleanup_stale_data_task` |

#### Progress Tracking
```python
class ProgressTracker:
    # Reports: current step, percentage, ETA, details
    # Frontend polls /api/tasks/{id}/status/ for updates
```

### 9. **Data Quality & Profiling** 🏥
Automated data quality assessment and health scoring.

- **Quality Score**: 0-100 based on completeness, duplicates, outliers
- **Missing Data Detection**: Per-column null percentage
- **Duplicate Detection**: Row-level duplicate identification
- **Outlier Detection**: IQR-based outlier flagging
- **Data Type Analysis**: Type consistency checks

### 10. **Modern UI/UX** 🎨

#### Design System
- **Theme**: Glassmorphism with frosted glass effects
- **Dark Mode**: Full dark theme with unified `localStorage` persistence (`'theme'` key)
- **Animations**: Gradient backgrounds, hover effects, loading states
- **Responsive**: Mobile-first design approach

#### UI Components
- **Query Modes**: AI Query, Direct SQL, Multi-Agent tabs
- **Dashboard Builder**: Drag-and-drop widget placement
- **Table Viewer**: Paginated data with sorting
- **Chart Visualizer**: Dynamic axis selection

---

## 🔌 API Endpoints (Current)

### Health & Status
```
GET  /api/health/                              # Docker health check
GET  /api/agents/status/                       # Multi-agent system status
```

### DataStore CRUD
```
GET  /api/datastores/                          # List all datastores
POST /api/datastores/upload/                   # Upload files (returns task_id)
GET  /api/datastores/{id}/                     # Get datastore details
DELETE /api/datastores/{id}/delete/            # Delete datastore
GET  /api/datastores/{id}/download/            # Download SQLite file
```

### Online Database
```
POST /api/datastores/connect/                  # Connect to online DB
POST /api/datastores/test-connection/          # Test connection string
POST /api/datastores/{id}/refresh/             # Refresh metadata
POST /api/datastores/{id}/index/               # Index for semantic search
```

### Queries
```
POST /api/datastores/{id}/query/               # Natural language query
POST /api/datastores/{id}/execute/             # Execute raw SQL
```

### Tables
```
GET  /api/datastores/{id}/tables/              # List tables
GET  /api/datastores/{id}/tables/{name}/rows/  # Get rows (paginated)
GET  /api/datastores/{id}/tables/{name}/schema/ # Get schema
```

### Cache Management
```
GET  /api/datastores/{id}/cache/status/        # Cache status
POST /api/datastores/{id}/cache/create-mirror/ # Create local cache
POST /api/datastores/{id}/cache/invalidate/    # Clear cache
GET  /api/datastores/{id}/cache/export-json/   # Export to JSON
POST /api/datastores/{id}/fast-query/          # Query from cache
```

### Multi-Agent System
```
POST /api/datastores/{id}/agent/query/         # Orchestrated AI query
POST /api/datastores/{id}/agent/dashboard/     # Generate dashboard
POST /api/datastores/{id}/agent/analyze/       # Statistical analysis
POST /api/datastores/{id}/agent/monitor/       # Data quality check
GET  /api/agents/sessions/{id}/                # Conversation history
DELETE /api/agents/sessions/{id}/              # Clear session
```

### Power BI Dashboard Engine
```
POST /api/datastores/{id}/dashboard/generate/  # AI dashboard generation
GET  /api/datastores/{id}/dashboards/          # List saved dashboards
POST /api/datastores/{id}/dashboards/          # Create dashboard
GET  /api/dashboards/{id}/                     # Get dashboard
PUT  /api/dashboards/{id}/                     # Update dashboard
DELETE /api/dashboards/{id}/                   # Delete dashboard
```

### Power BI Advanced Features
```
POST /api/datastores/{id}/powerbi/generate/    # Single-prompt dashboard
GET  /api/dashboards/{id}/export/              # Export as .dbia file
POST /api/datastores/{id}/powerbi/import/      # Import .dbia file
GET  /api/datastores/{id}/powerbi/cache/       # Cache status
POST /api/datastores/{id}/powerbi/cache/import/ # Import to cache
POST /api/datastores/{id}/powerbi/cache/invalidate/ # Clear cache
POST /api/datastores/{id}/powerbi/measure/     # Evaluate DAX measure
POST /api/datastores/{id}/powerbi/time-intelligence/ # Time calculations
GET  /api/dashboards/{id}/data/                # Widget data with filters
GET  /api/datastores/{id}/powerbi/suggest/{table}/ # Visualization suggestions
```

### Celery Tasks
```
GET  /api/tasks/{id}/status/                   # Get task status/progress
POST /api/datastores/{id}/index-async/         # Async indexing
POST /api/datastores/{id}/query-async/         # Async query
POST /api/datastores/{id}/scan-schema-async/   # Async schema scan
```

### Advanced DAX Formula Builder
```
GET  /api/dax/functions/                       # List all DAX functions with descriptions
GET  /api/dax/templates/                       # Get pre-built measure templates
GET  /api/dax/time-intelligence/               # Time intelligence wizard config
GET  /api/dax/providers/                       # Available LLM providers for generation
POST /api/datastores/{id}/dax/validate/        # Validate DAX formula
POST /api/datastores/{id}/dax/generate/        # AI-generate formula (multi-LLM)
POST /api/datastores/{id}/dax/autocomplete/    # Get autocomplete suggestions
POST /api/datastores/{id}/dax/execute/         # Execute DAX formula
GET  /api/datastores/{id}/dax/schema/          # Get schema for formula builder
```

### Data Modeling & Relationships
```
POST /api/datastores/{id}/data-model/analyze/               # AI-detect relationships
GET  /api/datastores/{id}/data-model/relationships/         # List all relationships
POST /api/datastores/{id}/data-model/relationships/         # Create relationship
GET  /api/datastores/{id}/data-model/relationships/{id}/    # Get relationship details
PUT  /api/datastores/{id}/data-model/relationships/{id}/    # Update relationship
DELETE /api/datastores/{id}/data-model/relationships/{id}/  # Delete relationship
POST /api/datastores/{id}/data-model/relationships/{id}/toggle/  # Toggle active/inactive
PUT  /api/datastores/{id}/data-model/relationships/{id}/cross-filter/  # Set cross-filter
GET  /api/datastores/{id}/data-model/diagram/               # D3.js diagram data
POST /api/datastores/{id}/data-model/userelationship/       # Generate USERELATIONSHIP DAX
```

---

## 📊 Database Schema

### Current Models

```python
class DataStore(models.Model):
    """Represents a database - local SQLite or online connection."""
    id = models.UUIDField(primary_key=True)
    name = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255, blank=True)
    source_type = models.CharField()  # 'local' or 'online'
    db_type = models.CharField()      # 'sqlite', 'postgresql', 'mysql', 'mssql'
    file_type = models.CharField()    # 'sqlite', 'csv', 'json', 'xml', 'sql'
    db_file = models.FileField(blank=True)
    file_size = models.BigIntegerField()
    checksum = models.CharField(max_length=64)
    # Online database fields
    connection_string = models.TextField(blank=True)
    host = models.CharField(max_length=255, blank=True)
    port = models.IntegerField(null=True)
    database_name = models.CharField(max_length=255, blank=True)
    username = models.CharField(max_length=255, blank=True)
    is_connected = models.BooleanField(default=False)
    # Metadata
    embedding_collection = models.CharField(max_length=255, unique=True)
    metadata = models.JSONField(default=dict)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    last_synced_at = models.DateTimeField(null=True)

class TableProfile(models.Model):
    """Table-level metadata and quality metrics."""
    datastore = models.ForeignKey(DataStore, related_name="tables")
    table_name = models.CharField(max_length=255)
    schema_sql = models.TextField()
    column_details = models.JSONField()      # Column names, types, stats
    row_count = models.BigIntegerField()
    sample_rows = models.JSONField()         # Representative data samples
    quality_score = models.IntegerField()    # 0-100 quality score
    quality_report = models.JSONField()      # Detailed quality metrics
    embedding_reference = models.CharField() # Qdrant collection reference

class OperationLog(models.Model):
    """Audit trail for all operations."""
    id = models.UUIDField(primary_key=True)
    datastore = models.ForeignKey(DataStore, null=True)
    action = models.CharField(max_length=128)
    prompt = models.TextField()
    llm_plan = models.JSONField()
    execution_payload = models.JSONField()
    response_payload = models.JSONField()
    status = models.CharField()  # 'pending', 'success', 'failed'
    error_message = models.TextField(blank=True)

class AnalyticsDashboard(models.Model):
    """Saved dashboard configurations."""
    id = models.UUIDField(primary_key=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    datastore = models.ForeignKey(DataStore)
    layout_config = models.JSONField()  # Widgets, measures, filters
    is_favorite = models.BooleanField()
    is_shared = models.BooleanField()
    share_link = models.CharField(max_length=100, blank=True)
    auto_refresh = models.BooleanField()
    refresh_interval_minutes = models.IntegerField()
    version = models.CharField(default="1.0")
```

---

## 🐳 Docker Deployment

### Services
| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `web`   | Custom (Django) | 8000 | Main web application |
| `redis` | redis:7-alpine | 6379 | Caching + Celery broker (256MB LRU) |
| `qdrant` | qdrant/qdrant:latest | 6333/6334 | Vector embeddings (REST + gRPC) |
| `celery-worker` | Custom (Django) | - | Background tasks (solo pool, concurrency=1) |
| `flower` | Custom (Django) | 5555 | Celery monitoring |

### Worker Configuration
```yaml
celery-worker:
  command: >
    celery -A localdbai worker 
    --pool=solo 
    --concurrency=1 
    --prefetch-multiplier=1 
    --max-tasks-per-child=10 
    --loglevel=INFO 
    -Q default,indexing,queries
```
- **solo pool**: Avoids process forking issues with SQLite
- **concurrency=1**: Processes one task at a time (prevents deadlocks)
- **prefetch-multiplier=1**: Takes one task at a time from queue
- **max-tasks-per-child=10**: Restarts worker after 10 tasks (memory management)

### Commands
```bash
# Start all services
docker-compose up --build -d

# View logs
docker-compose logs -f web

# Access services
# Web UI: http://localhost:8000
# Flower: http://localhost:5555
# Qdrant: http://localhost:6333

# Stop services
docker-compose down

# Rebuild after changes
docker-compose build --no-cache && docker-compose up -d
```

---

## 🔧 Configuration

### Environment Variables
```env
# Required - LLM Provider (choose one or more)
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_NAME=models/gemini-2.5-pro

# Groq (FREE alternative)
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL_NAME=llama-3.3-70b-versatile

# OpenRouter (Multi-model gateway)
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL_NAME=nvidia/nemotron-3-nano-30b-a3b:free

# HuggingFace (DeepSeek and other models)
HUGGINGFACE_API_KEY=your_huggingface_api_key
HUGGINGFACE_MODEL_NAME=deepseek-ai/DeepSeek-V3.2

# Embedding Model
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2

# Qdrant (auto-configured in Docker)
QDRANT_URL=http://qdrant:6333

# Celery
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0

# Redis Cache
REDIS_URL=redis://redis:6379/1

# Django
DEBUG=True
SECRET_KEY=your_secret_key
```

### Requirements (Key Packages)
```
# Core Framework
Django>=4.2,<5.0
djangorestframework>=3.14.0
gunicorn>=21.2.0

# AI/ML
qdrant-client>=1.7.0
sentence-transformers>=2.2.0
google-generativeai>=0.3.0
openai>=1.0.0              # For Groq/OpenRouter
huggingface_hub>=0.20.0    # For HuggingFace Inference API

# Database Drivers
psycopg2-binary>=2.9.0     # PostgreSQL
PyMySQL>=1.1.0             # MySQL
cryptography>=41.0.0       # Required for MySQL sha256/caching_sha2 auth
pyodbc>=4.0.39             # SQL Server
sqlalchemy>=2.0.0

# Data Processing
pandas>=2.0.0
numpy>=1.24.0

# Background Tasks
celery>=5.3.0
flower>=2.0.0
redis>=5.0.0
```

---

## 📈 Project Metrics

| Metric | Value |
|--------|-------|
| **Total Python Files** | 54 |
| **Total Lines of Code** | ~30,000+ |
| **API Endpoints** | 60+ |
| **API View Classes** | 77 |
| **Celery Tasks** | 7 |
| **Template Pages** | 12 |
| **Docker Services** | 5 |
| **Supported File Formats** | 5 (SQLite, CSV, JSON, XML, SQL) |
| **Supported Databases** | 4 (SQLite, PostgreSQL, MySQL, MSSQL) |
| **Supported LLM Providers** | 4 (Gemini, Groq, HuggingFace, OpenRouter) |
| **DAX Functions** | 40+ |
| **Chart Types** | 5 (Bar, Line, Pie, Scatter, KPI) |

### File Sizes (Key Components)
| File | Size |
|------|------|
| `operations.py` | 67.7KB (1595 lines) |
| `advanced_dax_engine.py` | 60KB (1502 lines) |
| `dashboard_generator.py` | 46KB |
| `db_connection.py` | 40KB |
| `relationship_engine.py` | 39KB |
| `llm_providers.py` | 27KB (781 lines) |
| `api_views.py` | 81KB (2010 lines) |

---

## 🛠️ Implementation Status

### ✅ Completed Features
- Core database ingestion and storage
- Natural language query interface
- Multi-Agent AI System (Orchestrator, SQL, Analyst, Reporter, Monitor)
- Multi-LLM Provider System (Gemini, Groq, HuggingFace, OpenRouter)
- Automatic LLM failover and recovery
- Power BI-like Dashboard Engine with AI generation
- Advanced DAX Formula Builder with 40+ functions
- DAX-like Measure Engine (SUM, AVG, YoY, MoM, YTD)
- Time Intelligence Wizard
- Qdrant vector database integration
- Celery background tasks with progress tracking
- Online database connections (PostgreSQL, MySQL, MSSQL)
- Redis caching for online database mirroring
- Data modeling with relationship detection
- Visual relationship diagram (D3.js)
- Unified dark/light theme system
- Interactive data visualization with Chart.js
- Data quality profiling and scoring
- Dashboard import/export (.dbia format)

### 🚀 Upcoming Features
- Advanced drill-down and drill-through
- Scheduled PDF report generation
- Row-level security (RLS)
- Collaborative bookmarks and sharing
- Incremental sync for online databases
- Real-time dashboard refresh via WebSocket
- More chart types (Heatmap, Treemap, Gauge)
- Natural language to DAX conversion improvements

---

## 📚 Learning Resources

| Technology | Documentation |
|------------|---------------|
| Django | https://docs.djangoproject.com/ |
| DRF | https://www.django-rest-framework.org/ |
| Chart.js | https://www.chartjs.org/ |
| TailwindCSS | https://tailwindcss.com/ |
| Qdrant | https://qdrant.tech/documentation/ |
| Celery | https://docs.celeryq.dev/ |
| Gemini AI | https://ai.google.dev/ |
| Groq | https://console.groq.com/docs |
| OpenRouter | https://openrouter.ai/docs |
| HuggingFace | https://huggingface.co/docs |
| D3.js | https://d3js.org/ |

---

**Last Updated**: January 16, 2026  
**Project Status**: Production Ready / Active Development  
**Version**: 5.0 (Multi-Agent + Power BI Dashboard Engine + Multi-LLM)
