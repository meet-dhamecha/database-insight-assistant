# 📊 Database Insight Assistant - Complete Project Documentation

**Version:** 3.0 (with LlamaIndex, Groq & Docker Support)  
**Last Updated:** December 18, 2025  
**Project Type:** Django-based AI-Powered Database Analytics Platform

---

## 🎯 Project Overview

**Database Insight Assistant** is a local-first, AI-powered SQLite database explorer that combines natural language processing with advanced data analytics. Users can upload databases (SQLite, CSV, JSON, XML, SQL files), ask questions in plain English, and receive intelligent insights powered by Google Gemini AI.

### Core Value Proposition
- **Zero Cloud Dependencies**: All data stays local; only embeddings and AI queries use external services
- **Natural Language Interface**: Ask questions like "Show top 10 customers by revenue"
- **Multi-Database Operations**: Transfer data between databases, perform cross-database queries
- **Automated Data Quality Assessment**: Built-in data profiling and health scoring
- **Visual Analytics**: Interactive charts and data health dashboards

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
  - ChromaDB for vector storage
- **Data Processing**: Pandas, NumPy, SQLAlchemy
- **API**: Django REST Framework
- **Caching**: Redis (optional, for online database query caching)

#### Deployment
- **Docker**: Full Docker Compose setup with multi-service orchestration
- **Services**: Web (Django + Gunicorn), Redis
- **Production**: Gunicorn with thread-based workers for SQLite compatibility

### Project Structure

```
localdbai/
├── localdbai/                    # Django project root
│   ├── settings.py              # Configuration
│   ├── urls.py                  # URL routing
│   └── ingest/                  # Main application
│       ├── models.py            # Data models (DataStore, TableProfile, OperationLog)
│       ├── api_views.py         # REST API endpoints
│       ├── api_urls.py          # API routing
│       ├── ui_views.py          # Template views
│       ├── serializers.py       # DRF serializers
│       ├── signals.py           # Django signals for cleanup
│       └── services/            # Business logic layer
│           ├── operations.py    # Core orchestration
│           ├── llm_client.py    # Gemini AI integration
│           ├── llamaindex_service.py  # LlamaIndex Text-to-SQL & Agent
│           ├── embedding_manager.py  # ChromaDB integration
│           ├── sqlite_inspector.py   # Database introspection
│           ├── db_connection.py      # Online database connections
│           ├── data_profiler.py      # Data quality analysis
│           ├── file_converter.py     # CSV/JSON/XML to SQLite
│           ├── sandbox.py            # Safe SQL execution
│           └── storage.py            # File management
├── templates/ingest/
│   ├── index.html               # Upload & datastore list
│   └── datastore_detail.html   # Table viewer & analytics
├── media/databases/             # Uploaded database files
├── storage/chroma/              # Vector embeddings
├── storage/llamaindex/          # LlamaIndex indexes
├── Dockerfile                   # Docker image definition
├── docker-compose.yml           # Multi-service orchestration
├── .env                         # Environment variables
├── .env.example                 # Environment template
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

**Technical Implementation:**
- `file_converter.py`: Handles CSV/JSON/XML → SQLite conversion
- `operations.py::ingest_sqlite()`: Main ingestion orchestrator
- Pandas-based data parsing with error handling

### 2. **Intelligent Database Indexing** 🔍
- **Schema Extraction**: Automatic table/column discovery
- **Sample Data Collection**: Stores representative rows for context
- **Vector Embeddings**: Each table indexed with semantic embeddings
- **Metadata Storage**: Row counts, data types, relationships

**Technical Implementation:**
- `sqlite_inspector.py::describe_database()`: Schema introspection
- `embedding_manager.py`: ChromaDB integration for similarity search
- `TableProfile` model: Stores extracted metadata

### 3. **Natural Language Query Interface** 💬
- **AI-Powered Planning**: Gemini converts questions to SQL
- **Context-Aware**: Uses embeddings to find relevant tables
- **Cross-Database Queries**: Reference multiple databases in one query
- **Operation Logging**: Full audit trail of queries and results

**Technical Implementation:**
- `llm_client.py::GeminiClient`: Structured output generation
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

### 6. **Table Data Explorer** 🗂️
- **Paginated Views**: 250 records per page
- **Search & Filter**: Search tables by name
- **Column Details**: View schema, data types, sample data
- **Sorting**: Order by any column
- **Refresh Capability**: Update row counts on-demand

**Technical Implementation:**
- `api_views.py::DataStoreTableRowsView`: Pagination API
- jQuery-based dynamic loading
- Custom scrollbar styling

### 7. **Cross-Database Operations** 🔄
- **Data Transfer**: Copy rows between databases
- **Schema Replication**: Auto-create target tables
- **Filtered Transfers**: Apply WHERE conditions
- **Automatic Reindexing**: Keep metadata in sync

**Technical Implementation:**
- `operations.py::_copy_rows_between_datastores()`: Transfer logic
- Python-level row copying (no ATTACH DATABASE for security)
- Automatic duplicate prevention

### 8. **Security & Safety** 🔒
- **SQL Sandboxing**: Blocks dangerous statements (ATTACH, PRAGMA)
- **Read-Only Execution**: Queries run in safe mode
- **File Isolation**: Each database stored separately
- **Checksum Verification**: Detect file corruption
- **Operation Logging**: Full audit trail

**Technical Implementation:**
- `sandbox.py::execute_statements()`: SQL validation
- Whitelist/blacklist approach for SQL keywords
- Transaction management for data integrity

### 9. **Modern UI/UX** 🎨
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

### 10. **LlamaIndex Integration** 🦙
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
- VectorStoreIndex for schema embeddings
- NLSQLTableQueryEngine for Text-to-SQL

### 11. **Groq LLM Support** ⚡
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

### 12. **Online Database Connections** 🌐
- **PostgreSQL**: Full support via psycopg2
- **MySQL**: Full support via PyMySQL
- **SQL Server**: Full support via pyodbc
- **Live Queries**: Execute SQL directly on remote databases
- **Schema Discovery**: Auto-detect tables and columns

**Technical Implementation:**
- `db_connection.py`: Unified connection manager
- SQLAlchemy for database abstraction
- Connection pooling for performance
- Secure credential handling

### 13. **Docker Deployment** 🐳
- **Multi-Service Architecture**: Web + Redis containers
- **Production Ready**: Gunicorn with thread-based workers
- **Volume Persistence**: Data survives container restarts
- **Health Checks**: Automatic container health monitoring
- **Easy Scaling**: Ready for Kubernetes deployment

**Docker Services:**
| Service | Description | Port |
|---------|-------------|------|
| `web` | Django + Gunicorn | 8000 |
| `redis` | Query result caching | 6379 |

**Commands:**
```bash
docker-compose up --build -d    # Start all services
docker-compose logs -f web      # View logs
docker-compose down             # Stop services
docker-compose build --no-cache # Rebuild images
```

---

## 🚀 Proposed Power BI-Inspired Features

### **Phase 1: Core Analytics Enhancement** (High Priority)

#### 1.1 Interactive Dashboard Builder 📊
**Description:** Multi-widget dashboard with drag-and-drop layout

**Features:**
- Grid-based layout system (12-column responsive grid)
- Widget library: KPI cards, charts, tables, filters
- Save/load dashboard configurations (JSON storage)
- Dashboard templates (Sales, Operations, Quality)
- Real-time data refresh
- Cross-widget filtering

**Technical Approach:**
- **Frontend**: GridStack.js or React Grid Layout
- **Backend**: New `Dashboard` and `DashboardWidget` models
- **API**: Dashboard CRUD endpoints
- **Storage**: JSON configuration in database

**Database Schema:**
```python
class Dashboard(models.Model):
    name = models.CharField(max_length=255)
    datastore = models.ForeignKey(DataStore)
    layout_config = models.JSONField()  # Widget positions
    created_by = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

class DashboardWidget(models.Model):
    dashboard = models.ForeignKey(Dashboard)
    widget_type = models.CharField()  # 'chart', 'kpi', 'table'
    config = models.JSONField()  # Chart settings, filters
    position = models.JSONField()  # x, y, width, height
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

#### 2.2 DAX-like Measures with AI 🧮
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

**Database Schema:**
```python
class CalculatedMeasure(models.Model):
    datastore = models.ForeignKey(DataStore)
    table_name = models.CharField(max_length=255)
    measure_name = models.CharField(max_length=255)
    expression = models.TextField()  # SQL expression
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
```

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

#### 3.1 Report Builder & Export 📄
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

#### 3.3 Data Relationships & Model View 🔗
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

```python
class TableRelationship(models.Model):
    datastore = models.ForeignKey(DataStore)
    source_table = models.CharField(max_length=255)
    source_column = models.CharField(max_length=255)
    target_table = models.CharField(max_length=255)
    target_column = models.CharField(max_length=255)
    relationship_type = models.CharField()  # 'one-to-many', 'many-to-many'
```

#### 3.4 Bookmarks & Story Telling 📖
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

## 📊 Database Schema (Current + Proposed)

### Current Models

```python
# DataStore: Uploaded databases
- id (UUID)
- name (CharField)
- original_filename (CharField)
- file_type (CharField: sqlite, csv, json, xml, sql)
- db_file (FileField)
- file_size (BigIntegerField)
- uploaded_at (DateTimeField)
- embedding_collection (CharField)
- metadata (JSONField)
- checksum (CharField)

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
- action (CharField)
- prompt (TextField)
- llm_plan (JSONField)
- response_payload (JSONField)
- status (CharField: pending, success, failed)
- error_message (TextField)
- created_at (DateTimeField)
```

### Proposed Models

```python
# Dashboard: User-created dashboards
# DashboardWidget: Individual widgets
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

### DataStore Management
```
GET    /api/datastores/                    # List all datastores
GET    /api/datastores/{id}/               # Get datastore details
POST   /api/datastores/upload/             # Upload new files
DELETE /api/datastores/{id}/delete/        # Delete datastore
GET    /api/datastores/{id}/download/      # Download SQLite file
```

### Table Operations
```
GET    /api/datastores/{id}/tables/        # List tables
GET    /api/datastores/{id}/tables/{name}/rows/  # Get table rows
       ?limit=250&offset=0&order_by=column_name
```

### Query Interface
```
POST   /api/datastores/{id}/query/         # Natural language query
       Body: {
         "question": "Show top 10 customers",
         "related_datastores": ["uuid1", "uuid2"]
       }
```

### Proposed Endpoints
```
# Dashboards
GET    /api/dashboards/
POST   /api/dashboards/
GET    /api/dashboards/{id}/
PUT    /api/dashboards/{id}/
DELETE /api/dashboards/{id}/

# Measures
GET    /api/measures/
POST   /api/measures/create/  # AI-powered measure creation

# Relationships
GET    /api/datastores/{id}/relationships/
POST   /api/datastores/{id}/relationships/detect/  # Auto-detect

# Bookmarks
GET    /api/bookmarks/
POST   /api/bookmarks/
```

---

## 🛠️ Implementation Roadmap

### **Quarter 1: Foundation**
- ✅ Core database ingestion (DONE)
- ✅ Natural language queries (DONE)
- ✅ Basic visualizations (DONE)
- ✅ Data quality dashboard (DONE)
- 🔲 Dashboard builder framework
- 🔲 Advanced chart types

### **Quarter 2: Intelligence**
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

# LlamaIndex Configuration
LLAMAINDEX_ENABLED=True
LLAMAINDEX_MODEL_NAME=models/gemini-2.0-flash
LLAMAINDEX_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
LLAMAINDEX_CHUNK_SIZE=512
LLAMAINDEX_CACHE_TTL=600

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
```

### Installation (Docker - Recommended)
```bash
# Build and start all services
docker-compose up --build -d

# View logs
docker-compose logs -f web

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
chromadb>=0.4
sentence-transformers>=2.2
google-generativeai>=0.3

# LlamaIndex (Advanced AI)
llama-index>=0.10.0
llama-index-llms-gemini>=0.1.0
llama-index-llms-groq>=0.1.0
llama-index-embeddings-huggingface>=0.1.0

# Database Connectors
psycopg2-binary>=2.9.0    # PostgreSQL
PyMySQL>=1.1.0            # MySQL
pyodbc>=4.0.39            # SQL Server
sqlalchemy>=2.0.0

# Data Processing
pandas>=2.0
numpy>=1.24

# Caching
django-redis>=5.4.0
redis>=5.0.0
```

---

## 📈 Performance Considerations

### Current Optimizations
- **Pagination**: 250 records per page
- **Lazy Loading**: Tables loaded on-demand
- **Caching**: Metadata cached in Django models
- **Indexing**: ChromaDB for fast similarity search
- **Connection Pooling**: SQLite connections managed efficiently

### Proposed Optimizations
- **Redis Caching**: Cache frequently accessed data
- **Celery**: Async processing for heavy operations
- **Database Indexing**: Create indexes on frequently queried columns
- **CDN**: Serve static assets from CDN
- **Query Optimization**: Use EXPLAIN QUERY PLAN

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
- Database connectors (PostgreSQL, MySQL)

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
- **Lines of Code**: ~5,000+ (Python + JavaScript + HTML/CSS)
- **Models**: 3 (DataStore, TableProfile, OperationLog)
- **API Endpoints**: 8
- **Supported File Formats**: 5 (SQLite, CSV, JSON, XML, SQL)
- **Chart Types**: 4 (Bar, Line, Pie, Scatter)

### Proposed Expansion
- **New Models**: +8 (Dashboard, Widget, Measure, etc.)
- **New API Endpoints**: +15
- **Chart Types**: +8 (Heatmap, Treemap, Gauge, etc.)
- **Estimated LOC**: 15,000+

---

## 🎓 Learning Resources

### Technologies Used
- **Django**: https://docs.djangoproject.com/
- **DRF**: https://www.django-rest-framework.org/
- **Chart.js**: https://www.chartjs.org/
- **TailwindCSS**: https://tailwindcss.com/
- **Gemini AI**: https://ai.google.dev/
- **ChromaDB**: https://docs.trychroma.com/

---

## 📝 License

[Specify License - MIT, Apache 2.0, etc.]

---

## 🙏 Acknowledgments

- Google Gemini AI for natural language processing
- ChromaDB for vector embeddings
- Chart.js for visualization capabilities
- TailwindCSS for beautiful UI components
- Django community for excellent documentation

---

**Last Updated**: December 18, 2025  
**Project Status**: Active Development  
**Version**: 3.0 (LlamaIndex + Groq + Docker)
