# 📊 Database Insight Assistant

> **AI-Powered Database Analytics Platform** - Transform your data into insights using natural language

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Django](https://img.shields.io/badge/Django-4.2+-green.svg)](https://www.djangoproject.com/)
[![License](https://img.shields.io/badge/License-Proprietary-red.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)

**Database Insight Assistant** is a local-first, AI-powered database explorer that combines natural language processing with advanced data analytics. Upload databases, connect to online data sources, and ask questions in plain English to receive intelligent insights powered by a sophisticated Multi-Agent AI system.

---

## ✨ Key Features

### 🤖 Multi-Agent AI System
- **Intelligent Orchestration**: Specialized agents for SQL generation, statistical analysis, dashboard creation, and data quality monitoring
- **Multi-LLM Support**: Seamlessly integrates Gemini, Groq, HuggingFace, and OpenRouter with automatic failover
- **Conversation Memory**: Context-aware interactions across multiple chat turns

### 📊 Power BI-like Dashboard Engine
- **AI-Powered Dashboards**: Generate complete dashboards from natural language descriptions
- **DAX-like Measures**: 40+ functions including SUM, AVG, YoY, MoM, YTD, and time intelligence
- **Advanced Formula Builder**: Visual DAX editor with syntax highlighting and autocomplete
- **Interactive Visualizations**: KPI cards, bar/line/pie/scatter charts with cross-filtering

### 🔗 Data Modeling & Relationships
- **Visual Relationship Diagram**: Interactive D3.js force-directed graph
- **AI-Powered Detection**: Automatic relationship discovery using pattern matching and LLM analysis
- **Role-Playing Dimensions**: Support for multiple relationships between table pairs
- **Cross-Filtering**: Single and bidirectional filter propagation

### 🌐 Universal Database Support
- **Local Files**: SQLite, CSV, JSON, XML, SQL dumps
- **Online Databases**: PostgreSQL, MySQL, SQL Server with connection string support
- **Smart Caching**: Redis-based mirroring for 100x query speedup
- **Background Processing**: Celery-powered async operations with real-time progress tracking

### 🎨 Modern User Experience
- **Glassmorphism UI**: Beautiful frosted glass effects with dark/light theme
- **Drag & Drop**: Intuitive file upload interface
- **Real-time Updates**: Live progress tracking for background tasks
- **Responsive Design**: Mobile-first approach with TailwindCSS

---

## 🏗️ Architecture

### Technology Stack

| Component | Technology |
|-----------|------------|
| **Backend** | Django 4.2+ with Django REST Framework |
| **Database** | SQLite (metadata) + User databases (SQLite/PostgreSQL/MySQL/MSSQL) |
| **Vector DB** | Qdrant (high-performance vector search) |
| **Caching** | Redis (256MB LRU cache) |
| **Background Tasks** | Celery + Flower monitoring |
| **AI/ML** | Multi-Agent System with 4 specialized agents |
| **LLM Providers** | Gemini 2.5, Groq, HuggingFace, OpenRouter |
| **Embeddings** | Sentence Transformers (all-MiniLM-L6-v2) |
| **Frontend** | Vanilla JS + jQuery + TailwindCSS |
| **Charts** | Chart.js 4.x |
| **Data Modeling** | D3.js force-directed graphs |

### Project Structure

```
localdbai/
├── localdbai/                          # Django project root
│   ├── settings.py                    # Configuration
│   ├── celery.py                      # Celery configuration
│   └── ingest/                        # Main application
│       ├── models.py                  # DataStore, TableProfile, OperationLog, AnalyticsDashboard
│       ├── api_views.py               # 77 API view classes (2010 lines)
│       ├── api_urls.py                # 60+ API endpoints
│       ├── agent_views.py             # Multi-Agent API endpoints
│       ├── tasks.py                   # 7 Celery background tasks
│       └── services/                  # Business logic layer
│           ├── agents/                # Multi-Agent System (10 files)
│           │   ├── orchestrator.py    # Central coordinator
│           │   ├── sql_agent.py       # SQL generation specialist
│           │   ├── analyst_agent.py   # Statistical analysis
│           │   ├── reporter_agent.py  # Dashboard/report generation
│           │   ├── monitor_agent.py   # Data quality monitoring
│           │   └── llm_providers.py   # Multi-LLM provider system
│           ├── dashboard_engine/      # Power BI-like Engine
│           │   ├── dashboard_generator.py  # AI dashboard creation
│           │   ├── measure_engine.py       # DAX-like measures
│           │   ├── advanced_dax_engine.py  # 40+ DAX functions
│           │   └── cache_engine.py         # VertiPaq-like caching
│           ├── data_modeling/         # Relationship Management
│           │   └── relationship_engine.py  # Relationship detection
│           ├── operations.py          # Core orchestration (1595 lines)
│           ├── llm_client.py          # Gemini client adapter
│           ├── embedding_manager.py   # Qdrant integration
│           ├── db_connection.py       # Online database connections
│           └── data_profiler.py       # Quality analysis
├── templates/ingest/                  # 12 HTML templates
│   ├── index.html                     # Main UI
│   ├── advanced_dax_builder.html      # DAX Formula Builder
│   ├── powerbi_dashboard.html         # Dashboard builder
│   └── data_modeling.html             # Relationship visualization
├── docker-compose.yml                 # 5 services orchestration
├── Dockerfile                         # Container definition
├── requirements.txt                   # 41 Python packages
└── docs/                              # Documentation
```

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.11+**
- **Docker & Docker Compose** (recommended)
- **API Keys**: At least one LLM provider (Gemini/Groq/OpenRouter/HuggingFace)

### Option 1: Docker (Recommended)

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd localdbai
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env and add your API keys
   ```

3. **Start all services**
   ```bash
   docker-compose up --build -d
   ```

4. **Access the application**
   - Web UI: http://localhost:8000
   - Flower (Celery monitoring): http://localhost:5555
   - Qdrant Dashboard: http://localhost:6333/dashboard

### Option 2: Local Development

1. **Create virtual environment**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1  # Windows
   # source venv/bin/activate    # Linux/Mac
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env and add your API keys
   ```

4. **Run migrations**
   ```bash
   python manage.py migrate
   ```

5. **Start Redis** (required for Celery)
   ```bash
   docker run -d -p 6379:6379 redis:7-alpine
   ```

6. **Start services** (in separate terminals)
   ```bash
   # Terminal 1: Django server
   python manage.py runserver

   # Terminal 2: Celery worker
   celery -A localdbai worker -l INFO

   # Terminal 3: Flower monitoring (optional)
   celery -A localdbai flower --port=5555
   ```

---

## 📖 Usage Guide

### Uploading Databases

1. Navigate to http://localhost:8000
2. Drag and drop database files (`.db`, `.sqlite`, `.csv`, `.json`, `.xml`, `.sql`)
3. Wait for automatic indexing to complete
4. Start asking questions!

### Connecting to Online Databases

1. Click "Connect to Online Database"
2. Select database type (PostgreSQL/MySQL/SQL Server)
3. Enter connection details or connection string
4. Test connection and save
5. Background schema scanning begins automatically

### Asking Questions

**Natural Language Queries:**
```
"Show top 10 customers by revenue"
"What is the average order value by month?"
"Create a sales dashboard with revenue trends"
"Analyze correlation between price and quantity"
```

**Direct SQL:**
```sql
SELECT customer_name, SUM(total) as revenue
FROM orders
GROUP BY customer_name
ORDER BY revenue DESC
LIMIT 10;
```

### Creating Dashboards

1. Navigate to "Dashboard Builder"
2. Describe your dashboard: *"Create a sales dashboard with monthly revenue trends, top products, and regional breakdown"*
3. AI generates complete dashboard configuration
4. Customize widgets, filters, and layout
5. Save and share with team

### Building DAX Measures

1. Open "Advanced DAX Builder"
2. Use visual formula editor with autocomplete
3. Try pre-built templates (YoY Growth, Running Total, etc.)
4. Use Time Intelligence Wizard for date calculations
5. Validate and execute formulas

---

## 🔌 API Documentation

### Core Endpoints

#### DataStore Management
```http
GET    /api/datastores/                    # List all datastores
POST   /api/datastores/upload/             # Upload files
POST   /api/datastores/connect/            # Connect to online DB
GET    /api/datastores/{id}/               # Get datastore details
DELETE /api/datastores/{id}/delete/        # Delete datastore
```

#### Queries
```http
POST   /api/datastores/{id}/query/         # Natural language query
POST   /api/datastores/{id}/execute/       # Execute raw SQL
POST   /api/datastores/{id}/agent/query/   # Multi-agent AI query
```

#### Dashboards
```http
POST   /api/datastores/{id}/dashboard/generate/  # AI dashboard generation
GET    /api/datastores/{id}/dashboards/          # List dashboards
POST   /api/datastores/{id}/dashboards/          # Create dashboard
GET    /api/dashboards/{id}/                     # Get dashboard
PUT    /api/dashboards/{id}/                     # Update dashboard
DELETE /api/dashboards/{id}/                     # Delete dashboard
GET    /api/dashboards/{id}/export/              # Export as .dbia file
```

#### DAX Formula Builder
```http
GET    /api/dax/functions/                       # List DAX functions
GET    /api/dax/templates/                       # Pre-built templates
POST   /api/datastores/{id}/dax/validate/        # Validate formula
POST   /api/datastores/{id}/dax/generate/        # AI-generate formula
POST   /api/datastores/{id}/dax/execute/         # Execute formula
```

#### Data Modeling
```http
POST   /api/datastores/{id}/data-model/analyze/              # AI-detect relationships
GET    /api/datastores/{id}/data-model/relationships/        # List relationships
POST   /api/datastores/{id}/data-model/relationships/        # Create relationship
PUT    /api/datastores/{id}/data-model/relationships/{id}/   # Update relationship
DELETE /api/datastores/{id}/data-model/relationships/{id}/   # Delete relationship
GET    /api/datastores/{id}/data-model/diagram/              # Get diagram data
```

#### Background Tasks
```http
GET    /api/tasks/{id}/status/                   # Get task status
POST   /api/datastores/{id}/index-async/         # Async indexing
POST   /api/datastores/{id}/query-async/         # Async query
POST   /api/datastores/{id}/scan-schema-async/   # Async schema scan
```

For complete API documentation, see [docs/API.md](docs/API.md)

---

## ⚙️ Configuration

### Environment Variables

```env
# LLM Providers (configure at least one)
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_NAME=models/gemini-2.5-pro

GROQ_API_KEY=your_groq_api_key
GROQ_MODEL_NAME=llama-3.3-70b-versatile

OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL_NAME=nvidia/nemotron-3-nano-30b-a3b:free

HUGGINGFACE_API_KEY=your_huggingface_api_key
HUGGINGFACE_MODEL_NAME=deepseek-ai/DeepSeek-V3.2

# Embedding Model
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2

# Infrastructure (auto-configured in Docker)
QDRANT_URL=http://qdrant:6333
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0
REDIS_URL=redis://redis:6379/1

# Django
DEBUG=True
SECRET_KEY=your_secret_key
```

### Docker Services

| Service | Port | Purpose |
|---------|------|---------|
| **web** | 8000 | Django application |
| **redis** | 6379 | Caching + Celery broker (256MB LRU) |
| **qdrant** | 6333, 6334 | Vector embeddings (REST + gRPC) |
| **celery-worker** | - | Background task processing |
| **flower** | 5555 | Celery monitoring dashboard |

---

## 🧪 Testing

```bash
# Run all tests
python manage.py test

# Run specific test module
python manage.py test localdbai.ingest.tests.test_agents

# Run with coverage
coverage run --source='.' manage.py test
coverage report
```

---

## 🐳 Docker Deployment

### Production Deployment

1. **Update environment for production**
   ```env
   DEBUG=False
   SECRET_KEY=<strong-random-key>
   ALLOWED_HOSTS=yourdomain.com
   ```

2. **Build and start services**
   ```bash
   docker-compose -f docker-compose.prod.yml up --build -d
   ```

3. **Collect static files**
   ```bash
   docker-compose exec web python manage.py collectstatic --noinput
   ```

4. **Create superuser**
   ```bash
   docker-compose exec web python manage.py createsuperuser
   ```

### Monitoring

- **Flower Dashboard**: http://localhost:5555 - Monitor Celery tasks
- **Qdrant Dashboard**: http://localhost:6333/dashboard - Vector database metrics
- **Django Admin**: http://localhost:8000/admin - Application management

---

## 🤝 Contributing

**PROPRIETARY SOFTWARE - CONTRIBUTIONS RESTRICTED**

This is proprietary software. **Unsolicited contributions are NOT accepted.**

### For Authorized Contributors Only:

If you have been granted explicit written permission to contribute:

1. **Sign a Contributor License Agreement (CLA)**
2. **Follow the provided development guidelines**
3. **Submit changes through the authorized process**
4. **All contributions become property of the Owner**

### Want to Contribute?

Contact the Owner for information about:
- Partnership opportunities
- Authorized contributor status
- Commercial licensing agreements

**Note**: Any unauthorized modifications or derivative works violate the license terms.

---

## 📊 Project Metrics

| Metric | Value |
|--------|-------|
| **Total Python Files** | 54 |
| **Lines of Code** | ~30,000+ |
| **API Endpoints** | 60+ |
| **Celery Tasks** | 7 |
| **Template Pages** | 12 |
| **Docker Services** | 5 |
| **Supported File Formats** | 5 (SQLite, CSV, JSON, XML, SQL) |
| **Supported Databases** | 4 (SQLite, PostgreSQL, MySQL, MSSQL) |
| **LLM Providers** | 4 (Gemini, Groq, HuggingFace, OpenRouter) |
| **DAX Functions** | 40+ |
| **Chart Types** | 5 (Bar, Line, Pie, Scatter, KPI) |

---

## 🔒 Security

- **SQL Injection Protection**: All queries are validated and sanitized
- **Sandboxed Execution**: SQL runs in isolated environments
- **No Database Attachments**: Cross-database operations use Python-level copying
- **API Key Security**: Environment variables for sensitive credentials
- **Audit Trail**: Complete operation logging for traceability

---

## 📝 License

**PROPRIETARY SOFTWARE - ALL RIGHTS RESERVED**

This project is licensed under a **Strict Proprietary License**. See the [LICENSE](LICENSE) file for complete terms.

### Key Restrictions:
- ❌ **No Commercial Use** - Cannot be used for any commercial purpose
- ❌ **No Modification** - Cannot modify, adapt, or create derivative works
- ❌ **No Distribution** - Cannot distribute, sublicense, or transfer
- ❌ **No Public Hosting** - Cannot host on servers accessible to third parties
- ✅ **Personal Evaluation Only** - Can view and run locally for non-commercial purposes

### Commercial Licensing:
For commercial use, enterprise licensing, or any use beyond personal evaluation, you must obtain explicit written permission and enter into a separate commercial license agreement.

**Contact**: [Your Contact Information]

Copyright (c) 2026 Database Insight Assistant Team. All Rights Reserved.

---

## 🙏 Acknowledgments

- **Django** - The web framework for perfectionists with deadlines
- **Google Gemini** - Powerful AI language models
- **Qdrant** - High-performance vector database
- **Chart.js** - Beautiful, responsive charts
- **TailwindCSS** - Utility-first CSS framework
- **Celery** - Distributed task queue
- **D3.js** - Data visualization library

---

## 📞 Support

- **Documentation**: [docs/](docs/)
- **Issues**: [GitHub Issues](https://github.com/meetdhamecha123)
- **Discussions**: [GitHub Discussions](https://github.com/meetdhamecha123)

---

## 🗺️ Roadmap

### Version 6.0 (Planned)
- [ ] Advanced drill-down and drill-through
- [ ] Scheduled PDF report generation
- [ ] Row-level security (RLS)
- [ ] Collaborative bookmarks and sharing
- [ ] Incremental sync for online databases
- [ ] Real-time dashboard refresh via WebSocket
- [ ] More chart types (Heatmap, Treemap, Gauge)
- [ ] Natural language to DAX improvements

### Version 5.0 (Current)
- [x] Multi-Agent AI System
- [x] Multi-LLM Provider Support
- [x] Power BI-like Dashboard Engine
- [x] Advanced DAX Formula Builder
- [x] Data Modeling & Relationships
- [x] Celery Background Tasks
- [x] Online Database Support

---

**Made with ❤️ by the Database Insight Assistant Team**

