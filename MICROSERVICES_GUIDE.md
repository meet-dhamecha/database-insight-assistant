# 🏗️ Microservices Architecture Guide for Database Insight Assistant

**Version:** 1.0  
**Purpose:** Understanding microservices and when to implement them  
**Complexity:** Advanced  
**Recommended:** Only for large-scale deployments

---

## 📋 Table of Contents

1. [What are Microservices?](#what-are-microservices)
2. [Current vs Microservices Architecture](#current-vs-microservices-architecture)
3. [When to Use Microservices](#when-to-use-microservices)
4. [Proposed Architecture](#proposed-architecture)
5. [Implementation Example](#implementation-example)
6. [Communication Patterns](#communication-patterns)
7. [Challenges & Solutions](#challenges--solutions)
8. [Decision Framework](#decision-framework)

---

## What are Microservices?

### Definition

**Microservices** = Breaking a large application into small, independent services that:
- Run in separate processes
- Communicate via APIs (HTTP/REST, gRPC, message queues)
- Can be deployed independently
- Can use different technologies
- Own their own data

### Analogy

**Monolithic App (Current):**
```
Like a Swiss Army Knife
- All tools in one package
- Can't replace just the scissors
- If one tool breaks, whole thing is affected
```

**Microservices:**
```
Like a Toolbox
- Each tool is separate
- Can replace just the hammer
- If screwdriver breaks, hammer still works
```

---

## Current vs Microservices Architecture

### Current Architecture (Monolithic)

```
┌─────────────────────────────────────────────────┐
│           Django Application (Port 8000)        │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │  Upload Module                           │  │
│  │  - File handling                         │  │
│  │  - Format conversion                     │  │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │  AI Module                               │  │
│  │  - Gemini integration                    │  │
│  │  - Query planning                        │  │
│  │  - Embedding generation                  │  │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │  Analytics Module                        │  │
│  │  - Data quality analysis                 │  │
│  │  - Statistical computations              │  │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │  Query Module                            │  │
│  │  - SQL execution                         │  │
│  │  - Result formatting                     │  │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │  Shared Database (SQLite)                │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

**Characteristics:**
- ✅ Simple to develop
- ✅ Easy to test locally
- ✅ Single deployment
- ❌ All-or-nothing scaling
- ❌ Technology lock-in (Python/Django)
- ❌ Single point of failure

### Microservices Architecture

```
                    ┌─────────────────┐
                    │   API Gateway   │
                    │   (Kong/Nginx)  │
                    │   Port: 80      │
                    └────────┬─────────┘
                             │
            ┌────────────────┼────────────────┬────────────────┐
            │                │                │                │
    ┌───────▼──────┐  ┌──────▼──────┐  ┌─────▼───────┐  ┌────▼─────┐
    │   Upload     │  │  AI Service │  │  Analytics  │  │  Query   │
    │   Service    │  │  (FastAPI)  │  │  Service    │  │  Service │
    │   (Django)   │  │  Port: 8002 │  │  (Flask)    │  │  (Django)│
    │   Port: 8001 │  │             │  │  Port: 8003 │  │Port: 8004│
    └───────┬──────┘  └──────┬──────┘  └─────┬───────┘  └────┬─────┘
            │                │                │                │
            │  ┌─────────────▼────────────────▼────────────┐  │
            │  │         Message Broker (Redis/Kafka)      │  │
            │  └───────────────────────────────────────────┘  │
            │                                                  │
    ┌───────▼──────┐  ┌──────────────┐  ┌─────────────┐  ┌──▼──────┐
    │  Upload DB   │  │   AI DB      │  │Analytics DB │  │ Query DB│
    │ (PostgreSQL) │  │ (PostgreSQL) │  │(PostgreSQL) │  │(SQLite) │
    └──────────────┘  └──────────────┘  └─────────────┘  └─────────┘
```

**Characteristics:**
- ✅ Independent scaling
- ✅ Technology flexibility
- ✅ Fault isolation
- ✅ Team independence
- ❌ Complex deployment
- ❌ Network overhead
- ❌ Distributed debugging

---

## When to Use Microservices

### ✅ Use Microservices When:

1. **Large Team (>10 developers)**
   - Multiple teams working on different features
   - Need to avoid stepping on each other's toes

2. **Different Scaling Needs**
   - AI service needs 8 CPU cores
   - Upload service needs 2 CPU cores
   - Can't scale them together

3. **Technology Diversity**
   - Want to use FastAPI for AI (faster)
   - Want to use Node.js for real-time features
   - Want to use Go for high-performance queries

4. **Independent Deployment**
   - Need to update AI model without touching upload service
   - Frequent updates to different parts

5. **High Availability Requirements**
   - If one service fails, others continue
   - Critical for production systems

### ❌ Don't Use Microservices When:

1. **Small Team (<5 developers)**
   - Overhead outweighs benefits
   - Communication complexity

2. **Simple Application**
   - Current monolith works fine
   - No scaling issues

3. **Tight Coupling**
   - Services need to share a lot of data
   - Frequent cross-service calls

4. **Limited DevOps Experience**
   - Need expertise in Docker, Kubernetes, monitoring
   - Complex infrastructure

### For Your Project: **NOT RECOMMENDED YET**

**Current Situation:**
- ✅ Single developer/small team
- ✅ Monolith works well
- ✅ No scaling issues
- ❌ No need for independent deployment
- ❌ No technology diversity needs

**Recommendation:** Stick with monolithic architecture until you have:
- 10+ developers
- Clear scaling bottlenecks
- Need for different technologies

---

## Proposed Architecture (If Needed)

### Service Breakdown

#### 1. Upload Service (Django)
**Responsibility:** File upload and storage
**Port:** 8001
**Database:** PostgreSQL (metadata)
**Tech Stack:** Django, Celery

```python
# upload_service/views.py
from rest_framework.views import APIView
from rest_framework.response import Response

class UploadView(APIView):
    def post(self, request):
        file = request.FILES['file']
        
        # Save file
        datastore = save_file(file)
        
        # Publish event to message broker
        publish_event('file.uploaded', {
            'datastore_id': str(datastore.id),
            'filename': file.name
        })
        
        return Response({
            'id': datastore.id,
            'status': 'uploaded'
        })
```

#### 2. AI Service (FastAPI)
**Responsibility:** AI/ML operations
**Port:** 8002
**Database:** PostgreSQL (embeddings)
**Tech Stack:** FastAPI, Sentence Transformers, Gemini

```python
# ai_service/main.py
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class QueryRequest(BaseModel):
    question: str
    schema: dict

@app.post("/generate-sql")
async def generate_sql(request: QueryRequest):
    # Use Gemini to generate SQL
    sql = await gemini_client.generate_sql(
        request.question,
        request.schema
    )
    
    return {"sql": sql}

@app.post("/generate-embeddings")
async def generate_embeddings(text: str):
    # Generate embeddings
    embedding = model.encode(text)
    
    # Store in database
    await store_embedding(embedding)
    
    return {"status": "success"}

# Run: uvicorn main:app --port 8002
```

#### 3. Analytics Service (Flask)
**Responsibility:** Data quality analysis
**Port:** 8003
**Database:** PostgreSQL (quality metrics)
**Tech Stack:** Flask, Pandas, NumPy

```python
# analytics_service/app.py
from flask import Flask, request, jsonify
import pandas as pd

app = Flask(__name__)

@app.route('/analyze-quality', methods=['POST'])
def analyze_quality():
    data = request.json
    db_path = data['db_path']
    table_name = data['table_name']
    
    # Analyze quality
    quality_score = calculate_quality(db_path, table_name)
    
    return jsonify({
        'quality_score': quality_score,
        'timestamp': datetime.now().isoformat()
    })

def calculate_quality(db_path, table_name):
    # Quality analysis logic
    df = pd.read_sql(f"SELECT * FROM {table_name}", 
                     sqlite3.connect(db_path))
    
    missing_pct = df.isnull().sum().sum() / df.size * 100
    duplicates = df.duplicated().sum()
    
    score = 100 - missing_pct - (duplicates / len(df) * 10)
    
    return max(0, score)

# Run: flask run --port 8003
```

#### 4. Query Service (Django)
**Responsibility:** SQL execution
**Port:** 8004
**Database:** User databases (SQLite)
**Tech Stack:** Django

```python
# query_service/views.py
class ExecuteQueryView(APIView):
    def post(self, request):
        datastore_id = request.data['datastore_id']
        sql = request.data['sql']
        
        # Execute SQL safely
        results = execute_sql_safely(datastore_id, sql)
        
        return Response({
            'results': results,
            'row_count': len(results)
        })
```

---

## Implementation Example

### Step 1: Extract AI Service

**Create new FastAPI project:**

```bash
# Create directory
mkdir ai_service
cd ai_service

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Install dependencies
pip install fastapi uvicorn sentence-transformers google-generativeai
```

**Create `main.py`:**

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import google.generativeai as genai
from sentence_transformers import SentenceTransformer
import os

app = FastAPI(title="AI Service")

# Initialize models
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
gemini_model = genai.GenerativeModel('gemini-2.5-flash')
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

class QueryRequest(BaseModel):
    question: str
    schema: dict

class EmbeddingRequest(BaseModel):
    text: str

@app.post("/generate-sql")
async def generate_sql(request: QueryRequest):
    try:
        prompt = f"""
        Convert this question to SQL:
        Question: {request.question}
        Schema: {request.schema}
        
        Return only the SQL query.
        """
        
        response = gemini_model.generate_content(prompt)
        sql = response.text.strip()
        
        return {
            "sql": sql,
            "confidence": 0.95
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/generate-embedding")
async def generate_embedding(request: EmbeddingRequest):
    try:
        embedding = embedding_model.encode(request.text)
        
        return {
            "embedding": embedding.tolist(),
            "dimension": len(embedding)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
```

**Run service:**
```bash
uvicorn main:app --port 8002 --reload
```

### Step 2: Update Django to Call AI Service

**Update `localdbai/ingest/services/llm_client.py`:**

```python
import requests
from django.conf import settings

class GeminiClient:
    def __init__(self):
        self.ai_service_url = settings.AI_SERVICE_URL  # http://localhost:8002
    
    def generate_sql(self, question, schema):
        """Call AI service instead of direct Gemini call"""
        response = requests.post(
            f"{self.ai_service_url}/generate-sql",
            json={
                "question": question,
                "schema": schema
            },
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()['sql']
        else:
            raise Exception(f"AI service error: {response.text}")
```

**Update `settings.py`:**
```python
# Microservices URLs
AI_SERVICE_URL = os.getenv('AI_SERVICE_URL', 'http://localhost:8002')
ANALYTICS_SERVICE_URL = os.getenv('ANALYTICS_SERVICE_URL', 'http://localhost:8003')
```

### Step 3: Add API Gateway (Nginx)

**Create `nginx.conf`:**

```nginx
upstream django_upload {
    server localhost:8001;
}

upstream ai_service {
    server localhost:8002;
}

upstream analytics_service {
    server localhost:8003;
}

server {
    listen 80;
    server_name localhost;

    # Route to upload service
    location /api/upload/ {
        proxy_pass http://django_upload/api/upload/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Route to AI service
    location /api/ai/ {
        proxy_pass http://ai_service/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Route to analytics service
    location /api/analytics/ {
        proxy_pass http://analytics_service/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Default to upload service
    location / {
        proxy_pass http://django_upload/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## Communication Patterns

### 1. Synchronous (HTTP/REST)

**When to use:** Immediate response needed

```python
# Django calls AI service and waits
response = requests.post('http://ai-service:8002/generate-sql', 
                        json=data,
                        timeout=10)
sql = response.json()['sql']
```

**Pros:**
- ✅ Simple
- ✅ Immediate response

**Cons:**
- ❌ Blocking
- ❌ Cascading failures

### 2. Asynchronous (Message Queue)

**When to use:** Fire-and-forget, background processing

```python
# Django publishes event
publish_event('file.uploaded', {'datastore_id': '123'})

# AI service subscribes
@subscribe('file.uploaded')
def on_file_uploaded(event):
    generate_embeddings(event['datastore_id'])
```

**Pros:**
- ✅ Non-blocking
- ✅ Decoupled
- ✅ Fault tolerant

**Cons:**
- ❌ Complex
- ❌ Eventual consistency

### 3. Event-Driven (Kafka)

**When to use:** Real-time data streams, audit logs

```python
# Publish event
kafka_producer.send('datastore-events', {
    'event': 'query_executed',
    'datastore_id': '123',
    'query': 'SELECT * FROM users'
})

# Multiple services consume
@kafka_consumer('datastore-events')
def analytics_consumer(event):
    # Track query metrics
    pass

@kafka_consumer('datastore-events')
def audit_consumer(event):
    # Log for compliance
    pass
```

---

## Challenges & Solutions

### Challenge 1: Data Consistency

**Problem:** Each service has its own database

**Solution 1: Saga Pattern**
```python
# Distributed transaction
def create_datastore_saga(file):
    # Step 1: Upload service creates record
    datastore_id = upload_service.create(file)
    
    try:
        # Step 2: AI service creates embeddings
        ai_service.create_embeddings(datastore_id)
        
        # Step 3: Analytics service creates profile
        analytics_service.create_profile(datastore_id)
    except Exception:
        # Rollback: Delete datastore
        upload_service.delete(datastore_id)
        raise
```

**Solution 2: Event Sourcing**
```python
# Store all events, rebuild state
events = [
    {'type': 'datastore_created', 'id': '123'},
    {'type': 'embeddings_generated', 'id': '123'},
    {'type': 'quality_analyzed', 'id': '123'}
]
```

### Challenge 2: Service Discovery

**Problem:** How do services find each other?

**Solution: Service Registry (Consul, Eureka)**
```python
# Register service
service_registry.register('ai-service', 'http://localhost:8002')

# Discover service
ai_url = service_registry.discover('ai-service')
```

### Challenge 3: Monitoring

**Problem:** Errors span multiple services

**Solution: Distributed Tracing (Jaeger, Zipkin)**
```python
# Add trace ID to all requests
trace_id = generate_trace_id()

# Pass through all services
requests.post(ai_url, headers={'X-Trace-ID': trace_id})
```

---

## Decision Framework

### Should You Use Microservices?

**Answer these questions:**

1. **Team Size**
   - [ ] Do you have >10 developers?
   - [ ] Do you have multiple teams?

2. **Scaling**
   - [ ] Do different parts need different scaling?
   - [ ] Do you have >100,000 users?

3. **Technology**
   - [ ] Do you need different languages/frameworks?
   - [ ] Do you have specialized requirements?

4. **Deployment**
   - [ ] Do you need independent deployments?
   - [ ] Do you have CI/CD expertise?

5. **Complexity**
   - [ ] Can you handle distributed systems complexity?
   - [ ] Do you have DevOps resources?

**If you answered YES to <3 questions:** Stick with monolith  
**If you answered YES to 3-4 questions:** Consider microservices  
**If you answered YES to 5 questions:** Microservices recommended

---

## Conclusion

### For Your Project: **NOT RECOMMENDED**

**Current State:**
- ✅ Monolithic Django app works well
- ✅ Small team
- ✅ No scaling issues
- ✅ Simple deployment

**Recommendation:**
1. **Now:** Implement Redis + Celery (proven benefits)
2. **Later:** Add load balancer if needed
3. **Much Later:** Consider microservices if team grows to 10+

**Alternative:** **Modular Monolith**
- Keep single deployment
- Organize code into modules
- Clear boundaries between modules
- Can extract to microservices later if needed

```
localdbai/
├── upload/      # Upload module
├── ai/          # AI module
├── analytics/   # Analytics module
├── query/       # Query module
└── shared/      # Shared utilities
```

---

**Related Guides:**
- [KAFKA_GUIDE.md](KAFKA_GUIDE.md)
- [LOAD_BALANCER_GUIDE.md](LOAD_BALANCER_GUIDE.md)
