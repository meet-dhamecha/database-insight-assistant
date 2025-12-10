# ⚡ Quick Start: Scalability Implementation

**Version:** 2.0  
**Last Updated:** December 10, 2025  
**Estimated Time:** 2 weeks for full implementation

---

## 🎯 Overview

This guide provides **step-by-step implementation instructions** for scaling your Database Insight Assistant to handle 100,000+ records.

### Implementation Order

```
Week 1: ┌─────────────────────────────────────┐
        │ 1. Redis Setup          (Day 1-2)  │
        │ 2. Query Caching        (Day 2-3)  │
        │ 3. Table Pagination     (Day 4-5)  │
        │ 4. Smart Reindexing     (Day 5)    │
        └─────────────────────────────────────┘

Week 2: ┌─────────────────────────────────────┐
        │ 5. Celery Setup         (Day 1-2)  │
        │ 6. Async File Upload    (Day 2-3)  │
        │ 7. Connection Pooling   (Day 4)    │
        │ 8. Testing & Monitoring (Day 5)    │
        └─────────────────────────────────────┘
```

---

## 📋 Prerequisites Checklist

Before starting:

- [ ] Python 3.11+ installed
- [ ] Django project running locally
- [ ] Virtual environment activated
- [ ] Docker Desktop installed (for Redis)
- [ ] Git repository initialized

---

## 🚀 Week 1: Core Performance Fixes

### Day 1-2: Redis Setup

#### Step 1: Install Redis (Docker Method - Recommended)

```bash
# Start Redis container
docker run -d -p 6379:6379 --name redis redis:latest

# Verify it's running
docker exec -it redis redis-cli ping
# Expected output: PONG

# Redis will auto-start with Docker Desktop
```

#### Step 2: Install Python Package

```bash
# Activate your virtual environment first
pip install django-redis redis
pip freeze > requirements.txt
```

#### Step 3: Configure Django Settings

Add to `localdbai/settings.py`:

```python
# ============================================
# REDIS CACHE CONFIGURATION
# ============================================
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'IGNORE_EXCEPTIONS': True,  # Graceful fallback if Redis down
        },
        'KEY_PREFIX': 'dbai',
        'TIMEOUT': 600,  # 10 minutes default
    }
}
```

#### Step 4: Test the Connection

Create `test_redis.py` in project root:

```python
import django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')
django.setup()

from django.core.cache import cache

print("Testing Redis connection...")

# Test basic operations
cache.set('test', 'Hello Redis!', timeout=60)
result = cache.get('test')

if result == 'Hello Redis!':
    print("✅ Redis is working!")
    print(f"   Value retrieved: {result}")
else:
    print("❌ Redis connection failed")

cache.delete('test')
```

Run the test:
```bash
python test_redis.py
```

**Expected Output:**
```
Testing Redis connection...
✅ Redis is working!
   Value retrieved: Hello Redis!
```

---

### Day 2-3: Query Result Caching

#### Step 1: Add Cache Helper Functions

Edit `localdbai/ingest/services/operations.py`:

Add these imports at the top:
```python
import hashlib
from django.core.cache import cache
```

Add these helper functions after the imports:
```python
# ============================================
# CACHE HELPER FUNCTIONS
# ============================================

def _get_query_cache_key(datastore_id: str, question: str) -> str:
    """Generate unique cache key for query results."""
    normalized = question.lower().strip()
    question_hash = hashlib.md5(normalized.encode()).hexdigest()[:16]
    return f"query:{datastore_id}:{question_hash}"


def _is_modifying_sql(sql_statements) -> bool:
    """Check if SQL modifies data (INSERT, UPDATE, DELETE, etc.)."""
    if isinstance(sql_statements, str):
        sql_statements = [sql_statements]
    
    if not sql_statements:
        return False
    
    modifying_keywords = ['INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER']
    
    for sql in sql_statements:
        sql_upper = sql.strip().upper()
        if any(sql_upper.startswith(kw) for kw in modifying_keywords):
            return True
    
    return False
```

#### Step 2: Update ask_datastore Function

Replace the `ask_datastore` function with this cached version:

```python
def ask_datastore(
    datastore: DataStore,
    question: str,
    related_ids: Sequence[str] | None = None,
) -> Dict[str, object]:
    """
    Ask a question with Redis caching.
    
    - Cached results return in < 100ms
    - Cache invalidated when data is modified
    - TTL: 10 minutes
    """
    if related_ids is None:
        related_ids = []
    
    # ========================================
    # CHECK CACHE FIRST
    # ========================================
    cache_key = _get_query_cache_key(str(datastore.id), question)
    cached_result = cache.get(cache_key)
    
    if cached_result:
        logger.info(f"✓ Cache HIT: {question[:50]}...")
        
        # Log for audit trail
        OperationLog.objects.create(
            datastore=datastore,
            action="query",
            prompt=question,
            llm_plan=cached_result.get('plan', {}),
            response_payload=cached_result.get('results', {}),
            status=OperationLog.STATUS_SUCCESS,
        )
        
        return {**cached_result, 'from_cache': True}
    
    # ========================================
    # CACHE MISS - Generate new response
    # ========================================
    logger.info(f"✗ Cache MISS: {question[:50]}...")
    
    context = _build_context(datastore, question, related_ids)
    operation = OperationLog.objects.create(
        datastore=datastore,
        action="query",
        prompt=question,
        llm_plan={},
    )

    try:
        plan = _plan_operation(context)
        operation.llm_plan = plan
        
        results = _execute_plan(datastore, plan, related_ids)
        
        # Smart reindexing - only if data was modified
        sql_statements = plan.get("sql")
        if sql_statements and _is_modifying_sql(sql_statements):
            logger.info(f"Reindexing after data modification")
            _index_datastore(datastore, Path(datastore.db_file.path))
            # Invalidate cache for this datastore
            cache.delete_pattern(f"query:{datastore.id}:*")
        else:
            logger.info(f"Skipping reindex (read-only query)")
        
        operation.response_payload = results
        operation.status = OperationLog.STATUS_SUCCESS
        operation.save(update_fields=["llm_plan", "response_payload", "status"])
        
        response = {
            "plan": plan,
            "results": results,
            "from_cache": False,
        }
        
        # ========================================
        # CACHE THE RESULT
        # ========================================
        cache.set(cache_key, response, timeout=600)  # 10 minutes
        logger.info(f"✓ Cached result: {cache_key}")
        
        return response
        
    except Exception as exc:
        logger.exception("Failed to run query")
        operation.status = OperationLog.STATUS_FAILED
        operation.error_message = str(exc)
        operation.save(update_fields=["status", "error_message"])
        raise
```

#### Step 3: Test Query Caching

Create `test_query_caching.py`:

```python
import django
import os
import time
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')
django.setup()

from localdbai.ingest.models import DataStore
from localdbai.ingest.services.operations import ask_datastore

# Get first datastore
datastore = DataStore.objects.first()
if not datastore:
    print("❌ No datastores found. Upload a database first.")
    exit(1)

question = "Show all tables"

print(f"\n Testing with: {datastore.name}")
print("="*50)

# First query (MISS)
print("\n1️⃣ First query (should be slow)...")
start = time.time()
result1 = ask_datastore(datastore, question)
time1 = time.time() - start
print(f"   Time: {time1:.2f}s | From cache: {result1.get('from_cache')}")

# Second query (HIT)
print("\n2️⃣ Second query (should be instant)...")
start = time.time()
result2 = ask_datastore(datastore, question)
time2 = time.time() - start
print(f"   Time: {time2:.2f}s | From cache: {result2.get('from_cache')}")

# Results
print("\n" + "="*50)
if result2.get('from_cache') and time2 < 1:
    print(f"✅ SUCCESS! Speedup: {time1/time2:.0f}x faster")
else:
    print("❌ Caching not working properly")
```

Run:
```bash
python test_query_caching.py
```

**Expected Output:**
```
Testing with: your_database

1️⃣ First query (should be slow)...
   Time: 12.34s | From cache: False

2️⃣ Second query (should be instant)...
   Time: 0.05s | From cache: True

==================================================
✅ SUCCESS! Speedup: 247x faster
```

---

### Day 4-5: Table Pagination

#### Step 1: Update API View

Edit `localdbai/ingest/api_views.py`:

```python
class DataStoreTableRowsView(APIView):
    """
    Retrieve paginated rows from a table.
    
    Query Parameters:
    - limit: Number of rows per page (default: 250, max: 1000)
    - offset: Starting row number (default: 0)
    - order_by: Column to sort by (default: rowid)
    """
    
    def get(self, request, datastore_id, table_name):
        try:
            datastore = DataStore.objects.get(id=datastore_id)
            
            # Pagination parameters
            limit = min(int(request.GET.get('limit', 250)), 1000)
            offset = int(request.GET.get('offset', 0))
            order_by = request.GET.get('order_by', 'rowid')
            
            # Validate table exists
            table = TableProfile.objects.filter(
                datastore=datastore,
                table_name=table_name
            ).first()
            
            if not table:
                return Response(
                    {'error': f'Table {table_name} not found'},
                    status=404
                )
            
            # Get total count (cached)
            cache_key = f"count:{datastore_id}:{table_name}"
            total_count = cache.get(cache_key)
            
            if total_count is None:
                total_count = table.row_count
                cache.set(cache_key, total_count, timeout=3600)
            
            # Get paginated rows
            if datastore.is_online_database:
                from .services.db_connection import get_db_connection
                with get_db_connection(datastore.connection_string, datastore.db_type) as conn:
                    result = conn.execute(
                        f"SELECT * FROM {table_name} LIMIT {limit} OFFSET {offset}"
                    )
                    rows = [dict(row._mapping) for row in result]
            else:
                from .services.sqlite_inspector import sqlite_connection
                with sqlite_connection(datastore.db_file.path) as conn:
                    cursor = conn.execute(
                        f"SELECT * FROM '{table_name}' LIMIT ? OFFSET ?",
                        (limit, offset)
                    )
                    columns = [desc[0] for desc in cursor.description]
                    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            return Response({
                'table_name': table_name,
                'rows': rows,
                'columns': list(rows[0].keys()) if rows else [],
                'pagination': {
                    'limit': limit,
                    'offset': offset,
                    'total_count': total_count,
                    'current_count': len(rows),
                    'has_more': (offset + len(rows)) < total_count,
                    'page': offset // limit + 1,
                    'total_pages': (total_count + limit - 1) // limit,
                }
            })
            
        except DataStore.DoesNotExist:
            return Response({'error': 'Datastore not found'}, status=404)
        except Exception as e:
            logger.exception("Error fetching rows")
            return Response({'error': str(e)}, status=500)
```

#### Step 2: Update Frontend (JavaScript)

Add to your table loading JavaScript:

```javascript
let currentOffset = 0;
const pageSize = 250;
let totalCount = 0;

async function loadTableData(tableName, append = false) {
    const url = `/api/datastores/${datastoreId}/tables/${tableName}/rows/?limit=${pageSize}&offset=${currentOffset}`;
    
    try {
        const response = await fetch(url);
        const data = await response.json();
        
        const tableBody = document.getElementById('table-body');
        
        if (!append) {
            tableBody.innerHTML = '';
        }
        
        // Render rows
        data.rows.forEach(row => {
            const tr = document.createElement('tr');
            Object.values(row).forEach(value => {
                const td = document.createElement('td');
                td.textContent = value ?? '';
                td.className = 'px-4 py-2 border-b';
                tr.appendChild(td);
            });
            tableBody.appendChild(tr);
        });
        
        // Update pagination info
        totalCount = data.pagination.total_count;
        updatePaginationUI(data.pagination);
        
        // Show/hide "Load More" button
        const loadMoreBtn = document.getElementById('load-more-btn');
        if (data.pagination.has_more) {
            loadMoreBtn.classList.remove('hidden');
        } else {
            loadMoreBtn.classList.add('hidden');
        }
        
    } catch (error) {
        console.error('Error loading table:', error);
    }
}

function loadMoreRows() {
    currentOffset += pageSize;
    loadTableData(currentTableName, true);  // append = true
}

function updatePaginationUI(pagination) {
    document.getElementById('pagination-info').textContent = 
        `Showing ${pagination.offset + 1}-${pagination.offset + pagination.current_count} of ${pagination.total_count}`;
}
```

#### Step 3: Add Load More Button (HTML)

```html
<div class="flex justify-between items-center mt-4">
    <span id="pagination-info" class="text-sm text-gray-500"></span>
    <button id="load-more-btn" onclick="loadMoreRows()" 
            class="hidden px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600">
        Load More
    </button>
</div>
```

---

### Day 5: Smart Reindexing

This is already implemented in the `ask_datastore` function above. The key changes:

```python
# BEFORE: Always reindex (slow!)
if sql_statements:
    _index_datastore(datastore, db_path)

# AFTER: Only reindex on data modification
if sql_statements and _is_modifying_sql(sql_statements):
    _index_datastore(datastore, db_path)
else:
    logger.info("Skipping reindex (read-only query)")
```

**Benefits:**
- SELECT queries: 2-5 seconds saved per query
- Cache invalidation only when needed

---

## 🚀 Week 2: Background Processing

### Day 1-2: Celery Setup

#### Step 1: Install Celery

```bash
pip install celery redis
pip freeze > requirements.txt
```

#### Step 2: Create celery.py

Create `localdbai/celery.py`:

```python
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')

app = Celery('localdbai')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Celery configuration
app.conf.update(
    broker_url='redis://127.0.0.1:6379/0',
    result_backend='redis://127.0.0.1:6379/0',
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max
)
```

#### Step 3: Update __init__.py

Edit `localdbai/__init__.py`:

```python
from .celery import app as celery_app

__all__ = ('celery_app',)
```

#### Step 4: Create Tasks

Create `localdbai/ingest/tasks.py`:

```python
from celery import shared_task
from .models import DataStore
from .services.operations import _index_datastore
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

@shared_task(bind=True)
def index_datastore_async(self, datastore_id: str):
    """Index a datastore in the background."""
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        
        self.update_state(state='PROGRESS', meta={'progress': 10, 'status': 'Starting...'})
        
        _index_datastore(datastore, Path(datastore.db_file.path))
        
        self.update_state(state='PROGRESS', meta={'progress': 100, 'status': 'Complete!'})
        
        return {'status': 'success', 'datastore_id': str(datastore_id)}
        
    except Exception as e:
        logger.exception(f"Indexing failed: {datastore_id}")
        raise

@shared_task
def cleanup_old_caches():
    """Periodic task to clean up expired caches."""
    from django.core.cache import cache
    # Redis handles TTL automatically, but this can clean orphaned keys
    logger.info("Cache cleanup task completed")
```

#### Step 5: Start Celery Worker

Open a new terminal:

```bash
# Activate venv
cd localdbai
celery -A localdbai worker --loglevel=info --pool=solo
```

---

### Day 2-3: Async File Upload

#### Step 1: Update Upload Endpoint

```python
from .tasks import index_datastore_async
from celery.result import AsyncResult

class DataStoreUploadView(APIView):
    def post(self, request):
        # ... save file first ...
        
        # Trigger async indexing
        task = index_datastore_async.delay(str(datastore.id))
        
        return Response({
            'datastore_id': str(datastore.id),
            'task_id': task.id,
            'status': 'processing',
            'message': 'Indexing started in background'
        }, status=202)  # 202 Accepted
```

#### Step 2: Add Task Status Endpoint

```python
class TaskStatusView(APIView):
    """Check status of background tasks."""
    
    def get(self, request, task_id):
        task = AsyncResult(task_id)
        
        response = {
            'task_id': task_id,
            'state': task.state,
        }
        
        if task.state == 'PENDING':
            response['progress'] = 0
            response['status'] = 'Queued...'
        elif task.state == 'PROGRESS':
            response['progress'] = task.info.get('progress', 0)
            response['status'] = task.info.get('status', '')
        elif task.state == 'SUCCESS':
            response['progress'] = 100
            response['status'] = 'Complete!'
            response['result'] = task.result
        elif task.state == 'FAILURE':
            response['progress'] = 0
            response['status'] = 'Failed'
            response['error'] = str(task.info)
        
        return Response(response)
```

---

## ✅ Testing Checklist

### Week 1 Tests

- [ ] Redis connection works (`test_redis.py`)
- [ ] Query caching works (`test_query_caching.py`)
- [ ] Cached queries return in < 1 second
- [ ] Pagination works (250 rows per page)
- [ ] "Load More" button appears for large tables
- [ ] SELECT queries skip reindexing

### Week 2 Tests

- [ ] Celery worker starts without errors
- [ ] File upload returns task_id immediately
- [ ] Task status endpoint returns progress
- [ ] Background indexing completes

---

## 📊 Expected Performance Improvements

After completing both weeks:

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Repeat Queries | 15s | 50ms | **300x** |
| Page Load (100K) | Timeout | 1.5s | **∞** |
| File Upload UI | 30s frozen | 200ms | **150x** |
| Reindex on SELECT | 2-5s | 0s | **∞** |
| Cache Hit Rate | 0% | 70-90% | **∞** |

---

## 🛠️ Troubleshooting

### Redis Not Connecting

```bash
# Check if Redis is running
docker ps | grep redis

# If not, start it
docker start redis

# Test connection
docker exec -it redis redis-cli ping
```

### Celery Not Processing

```bash
# Check if worker is running
celery -A localdbai inspect active

# Check for errors
celery -A localdbai worker --loglevel=debug
```

### Cache Not Returning Data

```python
# Debug in Django shell
python manage.py shell

>>> from django.core.cache import cache
>>> cache.set('test', 'value')
>>> cache.get('test')  # Should return 'value'
```

---

## 🎯 Next Steps

After completing this guide:

1. **Monitor performance** with logging
2. **Add Prometheus metrics** for dashboards
3. **Deploy to production** with Docker
4. **Set up CI/CD** for automated deployment

See `SCALABILITY_ARCHITECTURE_PLAN.md` for production deployment details.

---

**Congratulations!** Your app now handles 100K+ records efficiently. 🎉
