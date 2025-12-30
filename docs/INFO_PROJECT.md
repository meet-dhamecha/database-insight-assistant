# 📊 Database Insight Assistant - Complete Project Documentation

**Version:** 4.0 (with LlamaIndex, Groq, Qdrant, Celery & Docker Support)  
**Last Updated:** December 29, 2025  
**Project Type:** Django-based AI-Powered Database Analytics Platform

---

## 🎯 Project Overview

**Database Insight Assistant** is a local-first, AI-powered SQLite database explorer that combines natural language processing with advanced data analytics. Users can upload databases (SQLite, CSV, JSON, XML, SQL files), ask questions in plain English, and receive intelligent insights powered by Google Gemini AI or Groq LLMs.

### Core Value Proposition
- **Zero Cloud Dependencies**: All data stays local; only embeddings and AI queries use external services
- **Natural Language Interface**: Ask questions like "Show top 10 customers by revenue"
- **Multi-Database Operations**: Transfer data between databases, perform cross-database queries
- **Online Database Support**: Connect to PostgreSQL, MySQL, SQL Server via connection strings
- **Automated Data Quality Assessment**: Built-in data profiling and health scoring
- **Visual Analytics**: Interactive charts, dashboards, and data health visualizations
- **Background Processing**: Celery-powered async operations for heavy tasks

--- 

## 🏗️ Current Architecture

### Technology Stack

#### Backend
- **Framework**: Django 4.x
- **Database**: SQLite (for app metadata), User-uploaded SQLite databases
- **Online Databases**: PostgreSQL, MySQL, SQL Server (via pyodbc)
- **AI/ML**:
  - Google Gemini Flash 2.5 (LLM for query planning)
  - **Groq LLM** (FREE alternative with high rate limits)
  - **LlamaIndex** (Advanced Text-to-SQL and Agent queries)
  - Sentence Transformers (all-MiniLM-L6-v2) for embeddings
  - **Qdrant** for vector storage (replaced ChromaDB)
- **Data Processing**: Pandas, NumPy, SQLAlchemy
- **API**: Django REST Framework
- **Caching**: Redis (for online database query caching)
- **Background Tasks**: Celery with Redis broker, Flower monitoring

#### Deployment
- **Docker**: Full Docker Compose setup with multi-service orchestration
- **Services**: Web (Django + Gunicorn), Redis, Qdrant, Celery Worker, Flower
- **Production**: Gunicorn with thread-based workers for SQLite compatibility

### Project Structure

```
localdbai/
├── localdbai/                    # Django project root
│   ├── settings.py              # Configuration
│   ├── urls.py                  # URL routing
│   ├── celery.py                # Celery configuration
│   └── ingest/                  # Main application
│       ├── models.py            # Data models (DataStore, TableProfile, OperationLog, AnalyticsDashboard)
│       ├── api_views.py         # REST API endpoints
│       ├── api_urls.py          # API routing
│       ├── ui_views.py          # Template views
│       ├── serializers.py       # DRF serializers
│       ├── signals.py           # Django signals for cleanup
│       ├── tasks.py             # Celery background tasks
│       └── services/            # Business logic layer
│           ├── operations.py    # Core orchestration
│           ├── llm_client.py    # Gemini AI integration
│           ├── llamaindex_service.py  # LlamaIndex Text-to-SQL & Agent
│           ├── embedding_manager.py   # Qdrant integration
│           ├── embedding.py           # Embedding utilities
│           ├── sqlite_inspector.py    # Database introspection
│           ├── db_connection.py       # Online database connections
│           ├── online_db_cache.py     # Redis caching for online DBs
│           ├── data_profiler.py       # Data quality analysis
│           ├── file_converter.py      # CSV/JSON/XML to SQLite
│           ├── sandbox.py             # Safe SQL execution
│           └── storage.py             # File management
├── templates/ingest/
│   ├── index.html               # Upload & datastore list (main UI)
│   ├── datastore_detail.html    # Table viewer & analytics
│   ├── dashboard_builder.html   # AI-powered dashboard creation
│   ├── data_modeling.html       # Data relationship visualization
│   ├── data_transformation.html # Data transformation tools
│   ├── dax_measures.html        # DAX-like calculated measures
│   ├── powerbi_features.html    # Power BI-inspired features
│   └── reports.html             # Report generation
├── media/databases/             # Uploaded database files
├── storage/                     # Local storage (fallback)
│   ├── qdrant/                  # Qdrant local storage (fallback mode)
│   └── llamaindex/              # LlamaIndex indexes
├── Dockerfile                   # Docker image definition
├── docker-compose.yml           # Multi-service orchestration
├── .env                         # Environment variables
├── .env.example                 # Environment template
├── requirements.txt             # Python dependencies
└── static/                      # Static assets
```

---

## 📦 Current Features (Implemented)

### 1. **Multi-Format Data Ingestion** 📥
- **Supported Formats**: SQLite (.db, .sqlite, .sqlite3), CSV, JSON, XML, SQL dumps
- **Auto-Conversion**: Non-SQLite files automatically converted to SQLite
- **Drag-and-Drop Upload**: Modern file upload interface
- **Multi-File Upload**: Process multiple files simultaneously
- **Checksum Validation**: Detect duplicate uploads
- **Background Indexing**: Files indexed asynchronously via Celery

**Technical Implementation:**
- `file_converter.py`: Handles CSV/JSON/XML → SQLite conversion
- `operations.py::ingest_sqlite()`: Main ingestion orchestrator
- `tasks.py`: Celery tasks for async indexing
- Pandas-based data parsing with error handling

### 2. **Intelligent Database Indexing** 🔍
- **Schema Extraction**: Automatic table/column discovery
- **Sample Data Collection**: Stores representative rows for context
- **Vector Embeddings**: Each table indexed with semantic embeddings via Qdrant
- **Metadata Storage**: Row counts, data types, relationships
- **Async Processing**: Heavy indexing runs in background via Celery

**Technical Implementation:**
- `sqlite_inspector.py::describe_database()`: Schema introspection
- `embedding_manager.py`: Qdrant integration for similarity search
- `embedding.py`: Embedding generation utilities
- `TableProfile` model: Stores extracted metadata

### 3. **Natural Language Query Interface** 💬
- **AI-Powered Planning**: Gemini/Groq converts questions to SQL
- **Context-Aware**: Uses embeddings to find relevant tables
- **Cross-Database Queries**: Reference multiple databases in one query
- **Operation Logging**: Full audit trail of queries and results
- **LlamaIndex Integration**: Advanced Text-to-SQL and Agent capabilities

**Technical Implementation:**
- `llm_client.py::GeminiClient`: Structured output generation
- `llamaindex_service.py`: LlamaIndex Text-to-SQL & Agent
- `operations.py::ask_datastore()`: Query orchestration
- `OperationLog` model: Stores prompts, plans, results

**Example Queries:**
```
"Show the first 10 rows from customers table"
"What's the average order value by month?"
"Transfer active users from DB A to DB B"
"Find all orders where amount > 1000"
```

### 4. **Data Quality & Health Dashboard** 🏥
- **Quality Scoring**: 0-100 score based on completeness, duplicates, outliers
- **Issue Detection**: Missing values, duplicates, outliers, data type problems
- **Visual Reports**: Circular progress indicators, issue lists
- **Column-Level Analysis**: Per-column statistics and quality metrics
- **Missing Values Chart**: Bar chart showing missing data by column

**Technical Implementation:**
- `data_profiler.py::generate_profile()`: Statistical analysis
- `data_profiler.py::assess_quality()`: Quality scoring algorithm
- Chart.js integration for visualizations

**Quality Metrics:**
- Missing data percentage (overall & per-column)
- Duplicate row detection
- Outlier identification (IQR method)
- Data type consistency
- Correlation analysis for numeric columns

### 5. **Interactive Data Visualization** 📊
- **Chart Types**: Bar, Line, Pie, Scatter
- **Dynamic Axis Selection**: Choose X/Y columns from dropdowns
- **Record Limiting**: Select 50, 100, 250, 500, 1000, or all records
- **Responsive Charts**: Auto-resize with dark mode support
- **Real-Time Generation**: Fetch data and render on-demand

**Technical Implementation:**
- Chart.js 4.4.0 for rendering
- Dynamic data fetching via AJAX
- Color-coded themes matching UI design

### 6. **AI-Powered Dashboard Builder** 📈
- **AI Generation**: Natural language to dashboard layouts
- **Multiple Widgets**: KPI cards, charts, tables
- **Save/Load Dashboards**: Persist dashboard configurations
- **Responsive Grid**: Flexible widget positioning
- **Cross-filtering**: Interactive widget connections

**Technical Implementation:**
- `AnalyticsDashboard` model: Stores dashboard configurations
- `DataStoreDashboardAIView`: AI-powered dashboard generation
- Dashboard CRUD endpoints for save/load

### 7. **Table Data Explorer** 🗂️
- **Paginated Views**: 250 records per page
- **Search & Filter**: Search tables by name
- **Column Details**: View schema, data types, sample data
- **Sorting**: Order by any column
- **Refresh Capability**: Update row counts on-demand

**Technical Implementation:**
- `api_views.py::DataStoreTableRowsView`: Pagination API
- jQuery-based dynamic loading
- Custom scrollbar styling

### 8. **Cross-Database Operations** 🔄
- **Data Transfer**: Copy rows between databases
- **Schema Replication**: Auto-create target tables
- **Filtered Transfers**: Apply WHERE conditions
- **Automatic Reindexing**: Keep metadata in sync

**Technical Implementation:**
- `operations.py::_copy_rows_between_datastores()`: Transfer logic
- Python-level row copying (no ATTACH DATABASE for security)
- Automatic duplicate prevention

### 9. **Security & Safety** 🔒
- **SQL Sandboxing**: Blocks dangerous statements (ATTACH, PRAGMA)
- **Read-Only Execution**: Queries run in safe mode
- **File Isolation**: Each database stored separately
- **Checksum Verification**: Detect file corruption
- **Operation Logging**: Full audit trail

**Technical Implementation:**
- `sandbox.py::execute_statements()`: SQL validation
- Whitelist/blacklist approach for SQL keywords
- Transaction management for data integrity

### 10. **Modern UI/UX** 🎨
- **Glassmorphism Design**: Frosted glass effects, backdrop blur
- **Dark Mode**: Full dark theme support with localStorage persistence
- **Gradient Animations**: Animated backgrounds and buttons
- **Responsive Layout**: Mobile-friendly design
- **Loading States**: Spinners and overlays for async operations
- **Hover Effects**: Interactive micro-animations

**Design System:**
- TailwindCSS utility classes
- Custom color palette (Indigo/Brand colors)
- Google Fonts (Inter)
- Custom scrollbars
- Shadow and glow effects

### 11. **LlamaIndex Integration** 🦙
- **Text-to-SQL**: Natural language to SQL using advanced NLSQLTableQueryEngine
- **SQL Agent**: Autonomous agent for complex multi-step queries
- **Schema Search**: Semantic search over table/column schemas
- **Hybrid Queries**: Combine document understanding with SQL queries
- **Response Caching**: Built-in caching for faster repeat queries

**Query Types:**
- **Auto**: Automatically selects best query method
- **Text-to-SQL**: Direct natural language to SQL conversion
- **Agent**: Multi-step reasoning for complex queries
- **Hybrid**: Uses schema context to improve SQL generation
- **Schema Search**: Find relevant tables/columns semantically

**Technical Implementation:**
- `llamaindex_service.py`: Comprehensive LlamaIndex integration
- SQLAlchemy engine for database connectivity
- VectorStoreIndex for schema embeddings (via Qdrant)
- NLSQLTableQueryEngine for Text-to-SQL

### 12. **Groq LLM Support** ⚡
- **FREE API**: No cost with high rate limits
- **Fast Inference**: Groq's LPU for low-latency responses
- **Automatic Fallback**: Uses Groq when Gemini quota is exhausted
- **Multiple Models**: Support for Llama 3.3, Mixtral, Gemma

**Available Models:**
| Model | Description |
|-------|-------------|
| `llama-3.3-70b-versatile` | Best quality (default) |
| `llama-3.1-8b-instant` | Fastest, good for quick queries |
| `mixtral-8x7b-32768` | Good balance of speed and quality |
| `gemma2-9b-it` | Google's Gemma model |

**Technical Implementation:**
- `llama-index-llms-groq` package
- Automatic detection of GROQ_API_KEY
- Falls back to Gemini if Groq not configured

### 13. **Online Database Connections** 🌐
- **PostgreSQL**: Full support via psycopg2
- **MySQL**: Full support via PyMySQL
- **SQL Server**: Full support via pyodbc
- **Live Queries**: Execute SQL directly on remote databases
- **Schema Discovery**: Auto-detect tables and columns
- **Connection Testing**: Validate connections before saving

**Technical Implementation:**
- `db_connection.py`: Unified connection manager
- SQLAlchemy for database abstraction
- Connection pooling for performance
- Secure credential handling

### 14. **Online Database Caching** ⚡ (NEW)
- **Redis Caching**: 100x faster queries via intelligent caching
- **Mirror Mode**: Create local cache of entire table
- **Query Result Caching**: Cache results of expensive queries
- **Cache Invalidation**: Manual and automatic cache clearing
- **JSON Export**: Export cached data to JSON files

**Technical Implementation:**
- `online_db_cache.py`: Redis-based caching service
- `DataStoreCacheStatusView`: Cache management API
- `DataStoreFastQueryView`: Fast cached queries
- Configurable TTL for cache entries

### 15. **Qdrant Vector Database** 🔍 (NEW - Replaced ChromaDB)
- **High Performance**: Fast similarity search at scale
- **Docker Integration**: Runs as a separate container
- **Persistent Storage**: Data survives container restarts
- **REST & gRPC**: Dual API support
- **Fallback Mode**: Local file storage when Docker unavailable

**Technical Implementation:**
- `qdrant-client>=1.7.0` package
- `llama-index-vector-stores-qdrant` for LlamaIndex integration
- Docker volume for persistent storage
- `embedding_manager.py`: Qdrant operations

### 16. **Celery Background Tasks** 📋 (NEW)
- **Async Indexing**: Database indexing in background
- **Schema Scanning**: Async schema detection for online DBs
- **Long Queries**: Offload heavy queries to workers
- **Progress Tracking**: Monitor task progress via API
- **Flower Dashboard**: Web-based monitoring at port 5555

**Available Tasks:**
- `index_datastore_task`: Index database for semantic search
- `scan_schema_task`: Scan online database schema
- `execute_query_task`: Run SQL queries asynchronously

**Technical Implementation:**
- `celery.py`: Celery app configuration
- `tasks.py`: Task definitions
- Redis as message broker
- Flower for monitoring

### 17. **Docker Deployment** 🐳
- **Multi-Service Architecture**: Web + Redis + Qdrant + Celery + Flower
- **Production Ready**: Gunicorn with thread-based workers
- **Volume Persistence**: Data survives container restarts
- **Health Checks**: Automatic container health monitoring
- **Easy Scaling**: Ready for Kubernetes deployment

**Docker Services:**
| Service | Description | Port |
|---------|-------------|------|
| `web` | Django + Gunicorn | 8000 |
| `redis` | Query result caching & Celery broker | 6379 |
| `qdrant` | Vector embeddings storage | 6333, 6334 |
| `celery-worker` | Background task processing | - |
| `flower` | Celery monitoring dashboard | 5555 |

**Commands:**
```bash
docker-compose up --build -d    # Start all services
docker-compose logs -f web      # View logs
docker-compose down             # Stop services
docker-compose build --no-cache # Rebuild images
```

---

## 🚀 Proposed Power BI-Inspired Features

### **Phase 1: Core Analytics Enhancement** (Partially Implemented ✅)

#### 1.1 Interactive Dashboard Builder 📊 ✅
**Description:** Multi-widget dashboard with drag-and-drop layout

**Features:**
- ✅ Grid-based layout system (12-column responsive grid)
- ✅ Widget library: KPI cards, charts, tables, filters
- ✅ Save/load dashboard configurations (JSON storage)
- ✅ Dashboard templates (Sales, Operations, Quality)
- 🔲 Real-time data refresh
- 🔲 Cross-widget filtering

**Database Schema:**
```python
class AnalyticsDashboard(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    datastore = models.ForeignKey(DataStore, on_delete=models.CASCADE)
    layout_config = models.JSONField(default=dict)  # Widget positions & config
    is_favorite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
```

#### 1.2 Advanced Chart Types 📈
**New Visualizations:**
- **Heatmap**: Correlation matrices, density plots
- **Treemap**: Hierarchical data (sales by category/product)
- **Waterfall**: Show cumulative effect of values
- **Gauge**: KPI indicators with thresholds
- **Funnel**: Conversion rate visualization
- **Sankey**: Flow diagrams
- **Combo Charts**: Bar + Line combined
- **Geographic Maps**: If location data present (Leaflet.js)

**Technical Approach:**
- Chart.js plugins for advanced types
- D3.js for complex visualizations (Sankey, Treemap)
- Plotly.js as alternative (more chart types)

#### 1.3 KPI Cards & Metrics 📌
**Features:**
- Large number displays
- Trend indicators (↑ 15% vs previous period)
- Sparklines (mini trend charts)
- Color-coded thresholds (red/yellow/green)
- Comparison periods (MoM, YoY, QoQ)
- Goal tracking with progress bars

**Technical Approach:**
- Reusable Vue/React components
- SQL aggregation functions
- Time-series analysis

#### 1.4 Advanced Filters & Slicers 🎚️
**Features:**
- Date range pickers (with presets: Last 7 days, This month, etc.)
- Multi-select dropdowns with search
- Numeric range sliders
- Cascading filters (Country → State → City)
- Filter sync across all widgets
- Save filter presets

**Technical Approach:**
- **Frontend**: Select2, Flatpickr for date pickers
- **State Management**: Redux or Vuex for filter state
- **Backend**: Dynamic SQL WHERE clause generation

---

### **Phase 2: Data Intelligence** (AI-Powered)

#### 2.1 Enhanced Natural Language Queries 💬
**Improvements:**
- **Auto-Suggest**: Show suggested questions based on schema
- **Query History**: Save and reuse past queries
- **Favorites**: Bookmark frequently used queries
- **Query Templates**: Pre-built queries for common patterns
- **Multi-Step Queries**: "Show sales, then break down by region"

**Technical Approach:**
- Extend `llm_client.py` with prompt engineering
- New `SavedQuery` model
- Query suggestion algorithm based on table metadata

#### 2.2 DAX-like Measures with AI 🧮 (Page Created ✅)
**Description:** Create calculated columns/measures using natural language

**Examples:**
```
"Create a measure for total revenue (price * quantity)"
"Calculate year-over-year growth percentage"
"Show running total of sales by date"
"Create a column for customer lifetime value"
```

**Technical Approach:**
- AI generates SQL expressions (CASE, window functions)
- Store as virtual columns in `TableProfile`
- Support for aggregations: SUM, AVG, COUNT, etc.
- Window functions: ROW_NUMBER, LAG, LEAD

#### 2.3 Auto-Insights & Anomaly Detection 🔍
**Features:**
- Automatic pattern detection (trends, seasonality)
- Outlier alerts
- Correlation discovery
- Data distribution analysis
- "Insights" panel with AI-generated observations

**Technical Approach:**
- Pandas statistical functions
- Scikit-learn for anomaly detection (Isolation Forest)
- AI summarization of findings

---

### **Phase 3: Professional Features**

#### 3.1 Report Builder & Export 📄 (Page Created ✅)
**Features:**
- Paginated report templates
- Export to PDF (WeasyPrint or ReportLab)
- Export to Excel (openpyxl)
- Export to PowerPoint (python-pptx)
- Scheduled reports (Celery + Celery Beat)
- Email delivery
- Custom branding (logo, colors)

**Technical Approach:**
- **PDF**: WeasyPrint (HTML → PDF)
- **Excel**: openpyxl with formatting
- **Scheduling**: Celery for async tasks
- **Email**: Django email backend

#### 3.2 Drill-Down & Drill-Through 🔍
**Features:**
- Click chart element → see underlying records
- Hierarchical drill-down (Year → Quarter → Month → Day)
- Breadcrumb navigation
- Drill-through to related tables (via foreign keys)
- Modal popups for detail views

**Technical Approach:**
- Chart.js onClick events
- Dynamic SQL generation based on clicked segment
- Modal components for detail views

#### 3.3 Data Relationships & Model View 🔗 (Page Created ✅)
**Features:**
- Visual relationship diagram (ER diagram)
- Auto-detect foreign keys
- Manual relationship creation
- Relationship-based filtering
- Lineage tracking

**Technical Approach:**
- **Visualization**: D3.js force-directed graph or Cytoscape.js
- **Detection**: Analyze column names and data patterns
- **Storage**: New `TableRelationship` model

#### 3.4 Data Transformation 🔄 (Page Created ✅)
**Features:**
- Column transformations (rename, type conversion)
- Data cleaning (trim, replace, remove duplicates)
- Calculated columns
- Pivot/Unpivot operations
- Join tables

**Technical Approach:**
- Pandas transformations
- SQL-based operations
- Transaction-safe modifications

#### 3.5 Bookmarks & Story Telling 📖
**Features:**
- Save current view state (filters, selections)
- Create presentation mode
- Step-by-step guided tours
- Annotations on charts
- Share bookmarks via URL

**Technical Approach:**
- Serialize UI state to JSON
- URL parameter encoding
- New `Bookmark` model

---

### **Phase 4: Enterprise Features** (Optional)

#### 4.1 Row-Level Security (RLS) 🔒
**Features:**
- User-based data filtering
- Role-based access control
- Dynamic security rules
- Audit logging

**Technical Approach:**
- Django authentication integration
- Dynamic WHERE clause injection
- Middleware for security enforcement

#### 4.2 Collaboration Features 👥
**Features:**
- Share dashboards via link
- Comments on visualizations
- @mentions for team members
- Version history
- Team workspaces

**Technical Approach:**
- WebSocket for real-time updates (Django Channels)
- New `Comment` and `Share` models
- Notification system

#### 4.3 Data Refresh & Live Connections 🔄
**Features:**
- Schedule automatic refreshes
- Incremental refresh (only new data)
- Real-time streaming (WebSocket)
- Change detection alerts

**Technical Approach:**
- Celery Beat for scheduling
- Django Channels for WebSocket
- Timestamp-based incremental logic

---

## 📊 Database Schema (Current)

### Current Models

```python
# DataStore: Uploaded databases + Online connections
- id (UUID)
- name (CharField)
- original_filename (CharField)
- source_type (CharField: 'local' or 'online')
- db_type (CharField: 'sqlite', 'postgresql', 'mysql', 'mssql')
- file_type (CharField: sqlite, csv, json, xml, sql)
- db_file (FileField)
- file_size (BigIntegerField)
- uploaded_at (DateTimeField)
- last_synced_at (DateTimeField)
- embedding_collection (CharField)
- metadata (JSONField)
- checksum (CharField)
# Online database fields:
- connection_string (TextField)
- host (CharField)
- port (IntegerField)
- database_name (CharField)
- username (CharField)
- is_connected (BooleanField)
- last_connection_error (TextField)

# TableProfile: Table metadata
- datastore (ForeignKey → DataStore)
- table_name (CharField)
- schema_sql (TextField)
- column_details (JSONField)
- row_count (BigIntegerField)
- sample_rows (JSONField)
- quality_score (IntegerField)
- quality_report (JSONField)
- embedding_reference (CharField)
- updated_at (DateTimeField)

# OperationLog: Query audit trail
- id (UUID)
- datastore (ForeignKey → DataStore)
- related_datastores (JSONField)
- acting_user (CharField)
- action (CharField)
- prompt (TextField)
- llm_plan (JSONField)
- execution_payload (JSONField)
- response_payload (JSONField)
- status (CharField: pending, success, failed)
- error_message (TextField)
- created_at (DateTimeField)

# AnalyticsDashboard: User-created dashboards
- id (UUID)
- name (CharField)
- description (TextField)
- datastore (ForeignKey → DataStore)
- layout_config (JSONField)  # Stores widget configurations
- is_favorite (BooleanField)
- created_at (DateTimeField)
- updated_at (DateTimeField)
```

### Proposed Models

```python
# CalculatedMeasure: AI-generated measures
# TableRelationship: Foreign key relationships
# Bookmark: Saved view states
# SavedQuery: Reusable queries
# ScheduledReport: Automated reports
# Comment: Collaboration comments
# Share: Dashboard sharing
```

---

## 🔌 API Endpoints (Current)

### Health Check
```
GET    /api/health/                         # Health check for Docker/load balancers
```

### DataStore Management
```
GET    /api/datastores/                     # List all datastores
GET    /api/datastores/{id}/                # Get datastore details
POST   /api/datastores/upload/              # Upload new files
DELETE /api/datastores/{id}/delete/         # Delete datastore
GET    /api/datastores/{id}/download/       # Download SQLite file
```

### Online Database Connection
```
POST   /api/datastores/connect/             # Connect to online database
POST   /api/datastores/test-connection/     # Test connection string
POST   /api/datastores/{id}/refresh/        # Refresh online DB metadata
POST   /api/datastores/{id}/index/          # Index online DB for semantic search
```

### Table Operations
```
GET    /api/datastores/{id}/tables/         # List tables
GET    /api/datastores/{id}/tables/{name}/rows/   # Get table rows
       ?limit=250&offset=0&order_by=column_name
GET    /api/datastores/{id}/tables/{name}/schema/ # Get table schema
```

### Query Interface
```
POST   /api/datastores/{id}/query/          # Natural language query
       Body: {
         "question": "Show top 10 customers",
         "related_datastores": ["uuid1", "uuid2"]
       }
POST   /api/datastores/{id}/execute/        # Execute raw SQL
```

### Online Database Caching (NEW)
```
GET    /api/datastores/{id}/cache/status/           # Cache status
POST   /api/datastores/{id}/cache/create-mirror/    # Create local cache
POST   /api/datastores/{id}/cache/invalidate/       # Clear cache
GET    /api/datastores/{id}/cache/export-json/      # Export to JSON
POST   /api/datastores/{id}/fast-query/             # Query from cache
```

### LlamaIndex Integration
```
GET    /api/llamaindex/status/                      # Check availability
POST   /api/datastores/{id}/llamaindex/query/       # Unified query
POST   /api/datastores/{id}/llamaindex/text-to-sql/ # Text-to-SQL
POST   /api/datastores/{id}/llamaindex/schema-search/ # Schema search
POST   /api/datastores/{id}/llamaindex/agent/       # Agent queries
POST   /api/datastores/{id}/llamaindex/hybrid/      # Hybrid queries
POST   /api/datastores/{id}/llamaindex/clear-cache/ # Clear cache
POST   /api/datastores/{id}/llamaindex/build-index/ # Rebuild index
```

### Dashboard Endpoints
```
POST   /api/datastores/{id}/dashboard/generate/     # AI dashboard generation
GET    /api/datastores/{id}/dashboards/             # List dashboards
POST   /api/datastores/{id}/dashboards/             # Create dashboard
GET    /api/dashboards/{id}/                        # Get dashboard
PUT    /api/dashboards/{id}/                        # Update dashboard
DELETE /api/dashboards/{id}/                        # Delete dashboard
```

### Celery Task Management (NEW)
```
GET    /api/tasks/{task_id}/status/                 # Get task status
POST   /api/datastores/{id}/index-async/            # Async indexing
POST   /api/datastores/{id}/query-async/            # Async query
POST   /api/datastores/{id}/scan-schema-async/      # Async schema scan
```

---

## 🛠️ Implementation Roadmap

### **Quarter 1: Foundation** ✅
- ✅ Core database ingestion
- ✅ Natural language queries
- ✅ Basic visualizations
- ✅ Data quality dashboard
- ✅ Qdrant vector database (replaced ChromaDB)
- ✅ Celery background tasks
- ✅ Dashboard builder framework (basic)

### **Quarter 2: Intelligence** (In Progress)
- ✅ LlamaIndex integration
- ✅ Groq LLM support
- 🔲 Enhanced NL queries with suggestions
- 🔲 DAX-like measures
- 🔲 Auto-insights engine
- 🔲 Relationship detection

### **Quarter 3: Professional**
- 🔲 Report builder & export
- 🔲 Drill-down capabilities
- 🔲 Bookmarks & sharing
- 🔲 Advanced filters

### **Quarter 4: Enterprise**
- 🔲 Row-level security
- 🔲 Collaboration features
- 🔲 Scheduled refreshes
- 🔲 Mobile optimization

---

## 🎨 Design Philosophy

### Visual Design Principles
1. **Premium Aesthetics**: Glassmorphism, gradients, smooth animations
2. **Dark Mode First**: Optimized for both light and dark themes
3. **Micro-Interactions**: Hover effects, transitions, loading states
4. **Responsive**: Mobile-first approach
5. **Accessibility**: ARIA labels, keyboard navigation

### Color Palette
```css
Brand Colors:
- Primary: #6366f1 (Indigo 500)
- Secondary: #4f46e5 (Indigo 600)
- Accent: #818cf8 (Indigo 400)

Semantic Colors:
- Success: #10b981 (Emerald 500)
- Warning: #f59e0b (Amber 500)
- Error: #ef4444 (Red 500)
- Info: #06b6d4 (Cyan 500)
```

---

## 🔧 Configuration & Setup

### Environment Variables
```env
# Required - Choose ONE LLM provider
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_NAME=models/gemini-2.5-flash

# OR use Groq (FREE with high rate limits!)
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL_NAME=llama-3.3-70b-versatile

# Embedding Model
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2

# Qdrant Configuration (Docker auto-configured)
QDRANT_URL=http://qdrant:6333

# LlamaIndex Configuration
LLAMAINDEX_ENABLED=True
LLAMAINDEX_MODEL_NAME=models/gemini-2.0-flash
LLAMAINDEX_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
LLAMAINDEX_CHUNK_SIZE=512
LLAMAINDEX_CACHE_TTL=600

# Celery Configuration
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0

# Optional
DEBUG=True
SECRET_KEY=your_secret_key
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
REDIS_URL=redis://redis:6379/1
```

### Installation (Virtual Environment)
```bash
# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1  # Windows
source venv/bin/activate      # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Start server
python manage.py runserver

# (Optional) Start Celery worker
celery -A localdbai worker -l INFO
```

### Installation (Docker - Recommended)
```bash
# Build and start all services
docker-compose up --build -d

# View logs
docker-compose logs -f web

# Access services:
# - Web UI: http://localhost:8000
# - Flower (Celery monitoring): http://localhost:5555
# - Qdrant API: http://localhost:6333

# Stop services
docker-compose down

# Rebuild after code changes
docker-compose build --no-cache && docker-compose up -d
```

### Dependencies (Key Packages)
```
# Core Framework
Django>=4.2
djangorestframework>=3.14
django-cors-headers>=4.3.0
gunicorn>=21.2.0

# AI/ML
qdrant-client>=1.7.0
sentence-transformers>=2.2
google-generativeai>=0.3

# LlamaIndex (Advanced AI)
llama-index>=0.10.0
llama-index-core>=0.10.0
llama-index-llms-gemini>=0.1.0
llama-index-llms-groq>=0.1.0
llama-index-embeddings-huggingface>=0.1.0
llama-index-vector-stores-qdrant>=0.1.0

# Database Connectors
psycopg2-binary>=2.9.0    # PostgreSQL
PyMySQL>=1.1.0            # MySQL
pyodbc>=4.0.39            # SQL Server
sqlalchemy>=2.0.0

# Data Processing
pandas>=2.0
numpy>=1.24

# Background Tasks
celery>=5.3.0
flower>=2.0.0

# Caching
django-redis>=5.4.0
redis>=5.0.0
```

---

## 📈 Performance Considerations

### Current Optimizations
- **Pagination**: 250 records per page
- **Lazy Loading**: Tables loaded on-demand
- **Caching**: Redis for online DB queries (100x speedup)
- **Indexing**: Qdrant for fast similarity search
- **Connection Pooling**: SQLite/online DB connections managed efficiently
- **Background Processing**: Heavy tasks offloaded to Celery workers

### Proposed Optimizations
- **Database Indexing**: Create indexes on frequently queried columns
- **CDN**: Serve static assets from CDN
- **Query Optimization**: Use EXPLAIN QUERY PLAN
- **Query Result Cache**: Cache AI-generated queries

---

## 🔐 Security Features

### Current Security
- ✅ SQL injection prevention (parameterized queries)
- ✅ Dangerous SQL blocking (ATTACH, PRAGMA)
- ✅ File upload validation
- ✅ Checksum verification
- ✅ Operation audit logging

### Proposed Security
- 🔲 User authentication (Django Auth)
- 🔲 API rate limiting
- 🔲 CSRF protection
- 🔲 XSS prevention
- 🔲 Row-level security
- 🔲 Encryption at rest

---

## 🧪 Testing Strategy

### Current Testing
- Manual testing of core features
- API endpoint validation

### Proposed Testing
```python
# Unit Tests
- Model validation
- Service layer logic
- SQL generation

# Integration Tests
- API endpoints
- Database operations
- File uploads

# E2E Tests
- User workflows
- Dashboard creation
- Query execution

# Performance Tests
- Large dataset handling
- Concurrent users
- Query optimization
```

---

## 📚 Future Enhancements

### Advanced Analytics
- Machine learning model integration
- Predictive analytics
- Time series forecasting
- Clustering and segmentation

### Data Governance
- Data lineage tracking
- Impact analysis
- Data catalog
- Metadata management

### Integration
- REST API for external tools
- Webhook support
- Export to BI tools (Tableau, Power BI)
- More database connectors

---

## 🤝 Contributing Guidelines

### Code Standards
- PEP 8 for Python
- ESLint for JavaScript
- Type hints for Python functions
- Docstrings for all public methods

### Git Workflow
```bash
# Feature branches
git checkout -b feature/dashboard-builder

# Commit messages
feat: Add dashboard builder component
fix: Resolve chart rendering issue
docs: Update API documentation
```

---

## 📞 Support & Documentation

### Resources
- **README.md**: Quick start guide
- **API Documentation**: Swagger/OpenAPI (planned)
- **User Guide**: Step-by-step tutorials (planned)
- **Developer Docs**: Architecture deep-dive (this file)

### Contact
- Project Repository: [GitHub Link]
- Issue Tracker: [GitHub Issues]
- Email: [Contact Email]

---

## 📊 Project Metrics

### Current Status
- **Lines of Code**: ~15,000+ (Python + JavaScript + HTML/CSS)
- **Models**: 4 (DataStore, TableProfile, OperationLog, AnalyticsDashboard)
- **API Endpoints**: 30+
- **Supported File Formats**: 5 (SQLite, CSV, JSON, XML, SQL)
- **Chart Types**: 4 (Bar, Line, Pie, Scatter)
- **Docker Services**: 5 (Web, Redis, Qdrant, Celery, Flower)
- **Template Pages**: 10

### Proposed Expansion
- **New Models**: +6 (Measure, Relationship, Bookmark, etc.)
- **New API Endpoints**: +10
- **Chart Types**: +8 (Heatmap, Treemap, Gauge, etc.)
- **Estimated LOC**: 25,000+

---

## 🎓 Learning Resources

### Technologies Used
- **Django**: https://docs.djangoproject.com/
- **DRF**: https://www.django-rest-framework.org/
- **Chart.js**: https://www.chartjs.org/
- **TailwindCSS**: https://tailwindcss.com/
- **Gemini AI**: https://ai.google.dev/
- **Qdrant**: https://qdrant.tech/documentation/
- **LlamaIndex**: https://docs.llamaindex.ai/
- **Celery**: https://docs.celeryq.dev/
- **Groq**: https://console.groq.com/docs

---

## 📝 License

[Specify License - MIT, Apache 2.0, etc.]

---

## 🙏 Acknowledgments

- Google Gemini AI for natural language processing
- Groq for free, fast LLM inference
- Qdrant for vector embeddings storage
- LlamaIndex for advanced Text-to-SQL
- Chart.js for visualization capabilities
- TailwindCSS for beautiful UI components
- Django community for excellent documentation
- Celery for background task processing

---

**Last Updated**: December 29, 2025  
**Project Status**: Active Development  
**Version**: 4.0 (Qdrant + Celery + LlamaIndex + Groq + Docker)
