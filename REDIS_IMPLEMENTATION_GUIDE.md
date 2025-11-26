# 🔴 Redis Implementation Guide for Database Insight Assistant

**Version:** 1.0  
**Purpose:** Step-by-step guide to implement Redis caching  
**Estimated Time:** 4-6 hours

---

## 📋 Table of Contents

1. [What is Redis?](#what-is-redis)
2. [Installation](#installation)
3. [Django Configuration](#django-configuration)
4. [Caching Strategies](#caching-strategies)
5. [Implementation Examples](#implementation-examples)
6. [Performance Optimization](#performance-optimization)
7. [Monitoring & Debugging](#monitoring--debugging)
8. [Best Practices](#best-practices)

---

## What is Redis?

### Core Concepts

**Redis = Remote Dictionary Server**

Think of Redis as a super-fast dictionary (key-value store) that lives in RAM:

```python
# Python dictionary (in-memory, lost on restart)
cache = {
    'user_123': {'name': 'John', 'email': 'john@example.com'},
    'product_456': {'name': 'Laptop', 'price': 999}
}

# Redis (in-memory, persistent, shared across processes)
redis.set('user_123', json.dumps({'name': 'John', 'email': 'john@example.com'}))
redis.set('product_456', json.dumps({'name': 'Laptop', 'price': 999}))
```

### Why Redis is Fast

1. **In-Memory Storage**: Data stored in RAM (1000x faster than disk)
2. **Simple Data Structures**: Optimized for quick access
3. **Single-Threaded**: No locking overhead
4. **Efficient Serialization**: Binary protocol

### Redis vs Database

| Feature | Redis | SQLite/PostgreSQL |
|---------|-------|-------------------|
| Speed | 100,000+ ops/sec | 1,000-10,000 ops/sec |
| Storage | RAM (limited) | Disk (unlimited) |
| Persistence | Optional | Always |
| Query Language | Simple commands | SQL |
| Use Case | Cache, sessions | Permanent storage |

---

## Installation

### Windows Installation

**Option 1: WSL (Recommended)**
```powershell
# Install WSL
wsl --install

# Inside WSL
wsl
sudo apt update
sudo apt install redis-server

# Start Redis
sudo service redis-server start

# Test
redis-cli ping
# Should return: PONG
```

**Option 2: Native Windows**
```powershell
# Download from GitHub
# https://github.com/microsoftarchive/redis/releases
# Extract and run redis-server.exe

# Or use Chocolatey
choco install redis-64

# Start Redis
redis-server
```

**Option 3: Docker (Best for Development)**
```powershell
# Install Docker Desktop first
docker run -d -p 6379:6379 --name redis redis:latest

# Test
docker exec -it redis redis-cli ping
```

### Linux Installation

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install redis-server

# Start Redis
sudo systemctl start redis
sudo systemctl enable redis  # Auto-start on boot

# Test
redis-cli ping
```

### Verify Installation

```bash
# Connect to Redis CLI
redis-cli

# Test commands
127.0.0.1:6379> SET test "Hello Redis"
OK
127.0.0.1:6379> GET test
"Hello Redis"
127.0.0.1:6379> DEL test
(integer) 1
127.0.0.1:6379> exit
```

---

## Django Configuration

### Step 1: Install Python Packages

```bash
pip install redis django-redis
```

**Update `requirements.txt`:**
```txt
redis==5.0.1
django-redis==5.4.0
```

### Step 2: Configure Django Settings

**Update `localdbai/settings.py`:**

```python
# Add to INSTALLED_APPS
INSTALLED_APPS = [
    # ... existing apps
    'django_redis',
]

# Cache Configuration
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'PARSER_CLASS': 'redis.connection.HiredisParser',
            'CONNECTION_POOL_CLASS_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            },
            'SOCKET_CONNECT_TIMEOUT': 5,
            'SOCKET_TIMEOUT': 5,
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'IGNORE_EXCEPTIONS': True,  # Don't crash if Redis is down
        },
        'KEY_PREFIX': 'localdbai',
        'TIMEOUT': 300,  # 5 minutes default
    },
    
    # Separate cache for sessions
    'sessions': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/2',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'session',
        'TIMEOUT': 86400,  # 24 hours
    },
    
    # Cache for embeddings (long TTL)
    'embeddings': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/3',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'embedding',
        'TIMEOUT': 604800,  # 7 days
    },
}

# Use Redis for sessions (optional but recommended)
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'sessions'

# Redis connection settings
REDIS_HOST = '127.0.0.1'
REDIS_PORT = 6379
REDIS_DB = 1
```

### Step 3: Test Configuration

**Create `test_redis.py` in project root:**

```python
import django
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')
django.setup()

from django.core.cache import cache

# Test basic operations
print("Testing Redis connection...")

# Set value
cache.set('test_key', 'Hello from Redis!', timeout=60)
print("✓ Set value")

# Get value
value = cache.get('test_key')
print(f"✓ Get value: {value}")

# Delete value
cache.delete('test_key')
print("✓ Delete value")

# Test with complex data
data = {
    'name': 'Test Datastore',
    'tables': ['users', 'orders', 'products'],
    'row_count': 1000
}
cache.set('complex_data', data, timeout=300)
retrieved = cache.get('complex_data')
print(f"✓ Complex data: {retrieved}")

print("\n✅ Redis is working correctly!")
```

**Run test:**
```bash
python test_redis.py
```

---

## Caching Strategies

### 1. Cache-Aside (Lazy Loading)

**Most common pattern:**

```python
def get_data(key):
    # Try cache first
    data = cache.get(key)
    
    if data is None:
        # Cache miss - fetch from database
        data = Database.query(key)
        
        # Store in cache for next time
        cache.set(key, data, timeout=300)
    
    return data
```

**Pros:**
- Only cache what's actually used
- Simple to implement

**Cons:**
- First request is slow (cache miss)
- Cache can become stale

### 2. Write-Through

**Update cache when database is updated:**

```python
def update_data(key, value):
    # Update database
    Database.save(key, value)
    
    # Update cache immediately
    cache.set(key, value, timeout=300)
```

**Pros:**
- Cache always fresh
- No cache misses for updated data

**Cons:**
- Slower writes
- Wastes cache space if data not read

### 3. Write-Behind (Write-Back)

**Update cache first, database later:**

```python
def update_data(key, value):
    # Update cache immediately
    cache.set(key, value, timeout=300)
    
    # Queue database update for later
    celery_task.delay('update_db', key, value)
```

**Pros:**
- Fast writes
- Reduces database load

**Cons:**
- Risk of data loss
- Complex to implement

### 4. Time-Based Expiration

**Different TTL for different data:**

```python
# Frequently changing data - short TTL
cache.set('live_metrics', data, timeout=60)  # 1 minute

# Rarely changing data - long TTL
cache.set('table_schema', schema, timeout=3600)  # 1 hour

# Static data - very long TTL
cache.set('app_config', config, timeout=86400)  # 24 hours
```

---

## Implementation Examples

### Example 1: Cache Table Metadata

**Problem:** Every page load queries database for table list

**Before (Slow):**
```python
# localdbai/ingest/api_views.py
class DataStoreTablesView(APIView):
    def get(self, request, datastore_id):
        # Database query every time
        tables = TableProfile.objects.filter(
            datastore_id=datastore_id
        ).values('table_name', 'row_count', 'quality_score')
        
        return Response(list(tables))
```

**After (Fast):**
```python
from django.core.cache import cache

class DataStoreTablesView(APIView):
    def get(self, request, datastore_id):
        # Try cache first
        cache_key = f"tables_{datastore_id}"
        tables = cache.get(cache_key)
        
        if tables is None:
            # Cache miss - query database
            tables = list(TableProfile.objects.filter(
                datastore_id=datastore_id
            ).values('table_name', 'row_count', 'quality_score'))
            
            # Store in cache for 10 minutes
            cache.set(cache_key, tables, timeout=600)
        
        return Response(tables)
```

**Invalidate cache when data changes:**
```python
from django.core.cache import cache

class DataStoreDeleteView(APIView):
    def delete(self, request, datastore_id):
        # Delete from database
        DataStore.objects.filter(id=datastore_id).delete()
        
        # Invalidate cache
        cache.delete(f"tables_{datastore_id}")
        cache.delete(f"datastore_{datastore_id}")
        
        return Response(status=204)
```

### Example 2: Cache Query Results

**Cache AI-generated SQL queries:**

```python
# localdbai/ingest/services/operations.py
import hashlib
from django.core.cache import cache

def ask_datastore(datastore_id, question, related_datastores=None):
    # Create cache key from question
    cache_key = f"query_{datastore_id}_{hashlib.md5(question.encode()).hexdigest()}"
    
    # Check cache
    cached_result = cache.get(cache_key)
    if cached_result:
        return {
            **cached_result,
            'from_cache': True
        }
    
    # Generate new response
    result = _generate_ai_response(datastore_id, question, related_datastores)
    
    # Cache for 1 hour
    cache.set(cache_key, result, timeout=3600)
    
    return {
        **result,
        'from_cache': False
    }
```

### Example 3: Cache Embeddings

**Embeddings are expensive to compute:**

```python
# localdbai/ingest/services/embedding_manager.py
import hashlib
from django.core.cache import cache, caches

class EmbeddingManager:
    def __init__(self):
        self.embedding_cache = caches['embeddings']  # Use dedicated cache
    
    def get_embedding(self, text):
        # Create cache key
        text_hash = hashlib.sha256(text.encode()).hexdigest()
        cache_key = f"emb_{text_hash}"
        
        # Check cache
        embedding = self.embedding_cache.get(cache_key)
        
        if embedding is None:
            # Generate embedding
            embedding = self.model.encode(text)
            
            # Cache for 7 days
            self.embedding_cache.set(cache_key, embedding.tolist(), timeout=604800)
        
        return embedding
```

### Example 4: Cache Data Quality Scores

**Quality analysis is CPU-intensive:**

```python
# localdbai/ingest/api_views.py
class TableQualityView(APIView):
    def get(self, request, datastore_id, table_name):
        cache_key = f"quality_{datastore_id}_{table_name}"
        quality_data = cache.get(cache_key)
        
        if quality_data is None:
            # Expensive computation
            from .services.data_profiler import generate_profile
            
            datastore = DataStore.objects.get(id=datastore_id)
            quality_data = generate_profile(
                datastore.db_file.path,
                table_name
            )
            
            # Cache for 1 hour
            cache.set(cache_key, quality_data, timeout=3600)
        
        return Response(quality_data)
```

### Example 5: Cache Datastore List

**Homepage loads all datastores:**

```python
# localdbai/ingest/api_views.py
class DataStoreListView(APIView):
    def get(self, request):
        cache_key = "all_datastores"
        datastores = cache.get(cache_key)
        
        if datastores is None:
            datastores = list(DataStore.objects.all().values(
                'id', 'name', 'file_type', 'file_size', 'uploaded_at'
            ))
            
            # Cache for 5 minutes
            cache.set(cache_key, datastores, timeout=300)
        
        return Response(datastores)
    
    def post(self, request):
        # Create new datastore
        serializer = DataStoreSerializer(data=request.data)
        if serializer.is_valid():
            datastore = serializer.save()
            
            # Invalidate list cache
            cache.delete("all_datastores")
            
            return Response(serializer.data, status=201)
        
        return Response(serializer.errors, status=400)
```

---

## Performance Optimization

### Batch Operations

**Instead of:**
```python
for datastore_id in datastore_ids:
    cache.set(f"ds_{datastore_id}", data[datastore_id])
```

**Use:**
```python
# Set multiple keys at once
cache.set_many({
    f"ds_{ds_id}": data[ds_id]
    for ds_id in datastore_ids
}, timeout=300)

# Get multiple keys at once
results = cache.get_many([f"ds_{ds_id}" for ds_id in datastore_ids])
```

### Compression

**For large data:**
```python
import json
import zlib

def cache_large_data(key, data):
    # Serialize and compress
    json_data = json.dumps(data)
    compressed = zlib.compress(json_data.encode())
    
    cache.set(key, compressed, timeout=3600)

def get_large_data(key):
    compressed = cache.get(key)
    if compressed:
        json_data = zlib.decompress(compressed).decode()
        return json.loads(json_data)
    return None
```

### Cache Warming

**Pre-populate cache on startup:**
```python
# management/commands/warm_cache.py
from django.core.management.base import BaseCommand
from django.core.cache import cache
from localdbai.ingest.models import DataStore, TableProfile

class Command(BaseCommand):
    def handle(self, *args, **options):
        self.stdout.write("Warming cache...")
        
        # Cache all datastores
        datastores = list(DataStore.objects.all().values())
        cache.set("all_datastores", datastores, timeout=600)
        
        # Cache table metadata for each datastore
        for ds in DataStore.objects.all():
            tables = list(TableProfile.objects.filter(
                datastore=ds
            ).values())
            cache.set(f"tables_{ds.id}", tables, timeout=600)
        
        self.stdout.write(self.stdout.style.SUCCESS("✓ Cache warmed"))
```

**Run on startup:**
```bash
python manage.py warm_cache
```

---

## Monitoring & Debugging

### Redis CLI Commands

```bash
# Connect to Redis
redis-cli

# View all keys
KEYS *

# View keys matching pattern
KEYS localdbai:*

# Get value
GET localdbai:1:tables_abc123

# Delete key
DEL localdbai:1:tables_abc123

# View cache statistics
INFO stats

# Monitor real-time commands
MONITOR

# Clear all data (DANGEROUS!)
FLUSHDB
```

### Django Cache Statistics

**Create utility function:**
```python
# localdbai/ingest/utils/cache_stats.py
from django.core.cache import cache
import redis

def get_cache_stats():
    """Get Redis cache statistics"""
    r = redis.Redis(host='127.0.0.1', port=6379, db=1)
    info = r.info('stats')
    
    return {
        'total_keys': r.dbsize(),
        'hits': info.get('keyspace_hits', 0),
        'misses': info.get('keyspace_misses', 0),
        'hit_rate': info.get('keyspace_hits', 0) / 
                   (info.get('keyspace_hits', 0) + info.get('keyspace_misses', 1)) * 100,
        'memory_used': r.info('memory')['used_memory_human'],
    }
```

**Add API endpoint:**
```python
# localdbai/ingest/api_views.py
class CacheStatsView(APIView):
    def get(self, request):
        from .utils.cache_stats import get_cache_stats
        return Response(get_cache_stats())
```

### Logging Cache Operations

```python
import logging

logger = logging.getLogger(__name__)

def get_with_logging(cache_key):
    value = cache.get(cache_key)
    
    if value is None:
        logger.info(f"Cache MISS: {cache_key}")
    else:
        logger.info(f"Cache HIT: {cache_key}")
    
    return value
```

---

## Best Practices

### 1. Naming Conventions

```python
# Good: Descriptive, hierarchical keys
cache_key = f"datastore:{datastore_id}:tables"
cache_key = f"query:{datastore_id}:{query_hash}"
cache_key = f"embedding:{text_hash}"

# Bad: Unclear keys
cache_key = f"ds_{datastore_id}"
cache_key = "data"
```

### 2. TTL Guidelines

```python
# Very short (1-5 minutes) - Frequently changing data
cache.set('live_metrics', data, timeout=60)

# Short (5-30 minutes) - Semi-dynamic data
cache.set('table_list', tables, timeout=600)

# Medium (1-6 hours) - Rarely changing data
cache.set('quality_scores', scores, timeout=3600)

# Long (24+ hours) - Static data
cache.set('embeddings', vectors, timeout=86400)
```

### 3. Error Handling

```python
def safe_cache_get(key, default=None):
    try:
        return cache.get(key, default)
    except Exception as e:
        logger.error(f"Cache error: {e}")
        return default

def safe_cache_set(key, value, timeout=300):
    try:
        cache.set(key, value, timeout=timeout)
    except Exception as e:
        logger.error(f"Cache error: {e}")
```

### 4. Cache Invalidation

```python
# Invalidate related caches
def invalidate_datastore_caches(datastore_id):
    cache.delete_many([
        f"datastore:{datastore_id}",
        f"tables:{datastore_id}",
        f"quality:{datastore_id}",
        "all_datastores",  # List cache
    ])
```

### 5. Avoid Cache Stampede

**Problem:** Cache expires, 1000 requests hit database simultaneously

**Solution: Lock pattern**
```python
import time

def get_with_lock(cache_key, fetch_func, timeout=300):
    value = cache.get(cache_key)
    
    if value is None:
        lock_key = f"{cache_key}:lock"
        
        # Try to acquire lock
        if cache.add(lock_key, "locked", timeout=10):
            try:
                # We got the lock - fetch data
                value = fetch_func()
                cache.set(cache_key, value, timeout=timeout)
            finally:
                cache.delete(lock_key)
        else:
            # Someone else is fetching - wait
            time.sleep(0.1)
            value = cache.get(cache_key)
            
            if value is None:
                # Still not ready - fetch ourselves
                value = fetch_func()
    
    return value
```

---

## Performance Metrics

### Expected Improvements

| Operation | Before (DB) | After (Redis) | Speedup |
|-----------|-------------|---------------|---------|
| Get table list | 50ms | 1ms | 50x |
| Get quality scores | 500ms | 5ms | 100x |
| Get embeddings | 200ms | 2ms | 100x |
| Get query results | 100ms | 2ms | 50x |

### Monitoring

**Add to your views:**
```python
import time

def get_tables(datastore_id):
    start = time.time()
    
    cache_key = f"tables_{datastore_id}"
    tables = cache.get(cache_key)
    
    if tables is None:
        tables = list(TableProfile.objects.filter(datastore_id=datastore_id).values())
        cache.set(cache_key, tables, timeout=600)
        source = "database"
    else:
        source = "cache"
    
    duration = (time.time() - start) * 1000  # Convert to ms
    
    logger.info(f"get_tables from {source}: {duration:.2f}ms")
    
    return tables
```

---

## Troubleshooting

### Redis Not Starting

```bash
# Check if Redis is running
redis-cli ping

# If not, start it
sudo service redis-server start  # Linux
redis-server  # Windows

# Check logs
tail -f /var/log/redis/redis-server.log
```

### Connection Refused

```python
# Check Redis host/port in settings.py
CACHES = {
    'default': {
        'LOCATION': 'redis://127.0.0.1:6379/1',  # Verify this
    }
}
```

### Cache Not Working

```python
# Test directly
from django.core.cache import cache

cache.set('test', 'value')
print(cache.get('test'))  # Should print 'value'

# If None, check Redis connection
```

### Memory Issues

```bash
# Check Redis memory usage
redis-cli INFO memory

# Set max memory limit
redis-cli CONFIG SET maxmemory 256mb
redis-cli CONFIG SET maxmemory-policy allkeys-lru
```

---

## Next Steps

1. ✅ Install Redis
2. ✅ Configure Django
3. ✅ Implement caching in views
4. ✅ Test performance improvements
5. ✅ Monitor cache hit rates
6. ✅ Optimize TTL values

**Estimated Performance Gain:** 50-100x faster for cached data

---

**Related Guides:**
- [CELERY_IMPLEMENTATION_GUIDE.md](CELERY_IMPLEMENTATION_GUIDE.md)
- [LOAD_BALANCER_GUIDE.md](LOAD_BALANCER_GUIDE.md)
