# 🔴 Redis Implementation Guide

**Version:** 2.0  
**Last Updated:** December 10, 2025  
**Purpose:** Complete guide to implement Redis caching in Django

---

## 📋 Table of Contents

1. [What is Redis?](#what-is-redis)
2. [Installation Options](#installation-options)
3. [Django Configuration](#django-configuration)
4. [Caching Strategies](#caching-strategies)
5. [Implementation Examples](#implementation-examples)
6. [Cache Invalidation](#cache-invalidation)
7. [Monitoring & Debugging](#monitoring--debugging)
8. [Best Practices](#best-practices)
9. [Troubleshooting](#troubleshooting)

---

## What is Redis?

### Core Concepts

**Redis = Remote Dictionary Server**

Redis is an in-memory data store that acts as a super-fast cache:

```python
# Conceptually similar to Python dict
cache = {
    'user_123': {'name': 'John', 'email': 'john@example.com'},
    'query_abc': {'sql': 'SELECT * FROM users', 'results': [...]}
}

# But persisted, shared across processes, and FAST
```

### Why Redis?

| Feature | Redis | Database Query |
|---------|-------|----------------|
| Speed | < 1ms | 100-500ms |
| Operations/sec | 100,000+ | 1,000-5,000 |
| Memory | RAM | Disk |
| Best For | Repeated reads | Complex queries |

### Redis vs Other Caches

| Cache Type | Speed | Persistence | Shared | Use Case |
|------------|-------|-------------|--------|----------|
| **Python dict** | Fastest | No | No | Single request |
| **Django locmem** | Very Fast | No | No | Single process |
| **Redis** | Fast | Yes | Yes | Multi-process, production |
| **Memcached** | Fast | No | Yes | Simple caching |

---

## Installation Options

### Option 1: Docker (Recommended) ⭐

```bash
# Install Docker Desktop first, then:
docker run -d -p 6379:6379 --name redis redis:latest

# Verify
docker exec -it redis redis-cli ping
# Returns: PONG

# Stop/Start
docker stop redis
docker start redis
```

**Pros:** Easy, isolated, consistent across environments  
**Cons:** Requires Docker Desktop

### Option 2: WSL (Windows Subsystem for Linux)

```bash
# Open WSL terminal
wsl

# Install Redis
sudo apt update
sudo apt install redis-server -y

# Configure to accept Windows connections
sudo nano /etc/redis/redis.conf

# Find and change:
bind 127.0.0.1 ::1
# To:
bind 0.0.0.0 ::1

protected-mode yes
# To:
protected-mode no

# Save and restart
sudo service redis-server restart

# Verify
redis-cli ping
# Returns: PONG
```

**Pros:** Native Linux Redis, no Docker  
**Cons:** WSL networking can be tricky

### Option 3: Memurai (Windows Native)

```powershell
# Download from https://www.memurai.com/
# Install the MSI package
# Service starts automatically

# Verify
memurai-cli ping
# Returns: PONG
```

**Pros:** Native Windows, runs as service  
**Cons:** Not 100% Redis compatible

### Option 4: Redis Cloud (Production)

```python
# settings.py
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'rediss://username:password@redis-12345.c1.us-east-1.ec2.cloud.redislabs.com:12345/0',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'SSL': True,
        }
    }
}
```

**Pros:** Managed, scalable, no maintenance  
**Cons:** Monthly cost (~$5-50/month)

---

## Django Configuration

### Step 1: Install Package

```bash
pip install django-redis redis
```

### Step 2: Update settings.py

```python
# Redis Cache Configuration
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'IGNORE_EXCEPTIONS': True,  # Graceful fallback
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            },
            'SOCKET_CONNECT_TIMEOUT': 5,
            'SOCKET_TIMEOUT': 5,
        },
        'KEY_PREFIX': 'dbai',
        'TIMEOUT': 600,  # 10 minutes default
    }
}

# Optional: Use Redis for sessions
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'
```

### Step 3: Verify Connection

```python
# test_redis.py
import django
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')
django.setup()

from django.core.cache import cache

# Test operations
cache.set('test', 'Hello Redis!', timeout=60)
print(cache.get('test'))  # Should print: Hello Redis!

print("✅ Redis connected successfully!")
```

### Configuration Options Explained

```python
CACHES = {
    'default': {
        # Backend - which cache library to use
        'BACKEND': 'django_redis.cache.RedisCache',
        
        # Location - Redis connection string
        # Format: redis://[:password@]host[:port][/db_number]
        'LOCATION': 'redis://127.0.0.1:6379/1',
        
        'OPTIONS': {
            # Client class - Default is best for most cases
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            
            # Compression - Reduces memory, slight CPU overhead
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            
            # Graceful degradation - Don't crash if Redis is down
            'IGNORE_EXCEPTIONS': True,
        },
        
        # Key prefix - Namespace for this app's keys
        'KEY_PREFIX': 'dbai',
        
        # Default TTL in seconds (None = forever)
        'TIMEOUT': 600,
    }
}
```

---

## Caching Strategies

### Strategy 1: Cache-Aside (Lazy Loading)

```python
def get_data(key):
    # Try cache first
    data = cache.get(key)
    
    if data is None:
        # Cache miss - fetch from source
        data = expensive_database_query()
        cache.set(key, data, timeout=300)
    
    return data
```

**Best for:** Read-heavy workloads, data that changes infrequently

### Strategy 2: Write-Through

```python
def save_data(key, value):
    # Save to database
    database.save(key, value)
    
    # Update cache immediately
    cache.set(key, value, timeout=300)
```

**Best for:** Data that must be immediately consistent

### Strategy 3: Time-Based Expiration

```python
# Short TTL - frequently changing data
cache.set('live_stats', stats, timeout=60)  # 1 minute

# Medium TTL - semi-static data
cache.set('user_profile', profile, timeout=3600)  # 1 hour

# Long TTL - rarely changing data  
cache.set('app_config', config, timeout=86400)  # 24 hours
```

### Strategy 4: Version-Based Invalidation

```python
def get_cached_data(datastore_id, version):
    cache_key = f"data:{datastore_id}:v{version}"
    return cache.get(cache_key)

def invalidate_on_change(datastore_id):
    # Increment version instead of deleting all keys
    version_key = f"version:{datastore_id}"
    cache.incr(version_key)
```

---

## Implementation Examples

### Example 1: Cache AI Query Results

```python
import hashlib
from django.core.cache import cache

def _get_query_cache_key(datastore_id: str, question: str) -> str:
    """Generate unique cache key from question"""
    normalized = question.lower().strip()
    hash_val = hashlib.md5(normalized.encode()).hexdigest()[:16]
    return f"query:{datastore_id}:{hash_val}"

def ask_datastore(datastore, question, related_ids=None):
    # Check cache
    cache_key = _get_query_cache_key(str(datastore.id), question)
    cached = cache.get(cache_key)
    
    if cached:
        logger.info(f"✓ Cache HIT: {question[:50]}")
        return {**cached, 'from_cache': True}
    
    # Generate response
    logger.info(f"✗ Cache MISS: {question[:50]}")
    plan = _plan_operation(context)
    results = _execute_plan(datastore, plan, related_ids)
    
    response = {'plan': plan, 'results': results}
    
    # Cache for 10 minutes
    cache.set(cache_key, response, timeout=600)
    
    return {**response, 'from_cache': False}
```

### Example 2: Cache Table Metadata

```python
def get_table_metadata(datastore_id, table_name):
    cache_key = f"metadata:{datastore_id}:{table_name}"
    
    metadata = cache.get(cache_key)
    if metadata is None:
        # Expensive database query
        metadata = TableProfile.objects.get(
            datastore_id=datastore_id,
            table_name=table_name
        )
        metadata = {
            'columns': metadata.column_details,
            'row_count': metadata.row_count,
            'quality_score': metadata.quality_score,
        }
        cache.set(cache_key, metadata, timeout=3600)  # 1 hour
    
    return metadata
```

### Example 3: Cache API Responses

```python
from django.views.decorators.cache import cache_page
from rest_framework.decorators import api_view

# Cache entire view for 5 minutes
@cache_page(60 * 5)
@api_view(['GET'])
def datastore_list(request):
    return Response(DataStore.objects.all().values())

# Or manual caching with custom logic
class DataStoreListView(APIView):
    def get(self, request):
        cache_key = "all_datastores"
        data = cache.get(cache_key)
        
        if data is None:
            data = list(DataStore.objects.all().values())
            cache.set(cache_key, data, timeout=300)
        
        return Response(data)
```

### Example 4: Cache Row Counts

```python
def get_row_count(datastore_id, table_name):
    cache_key = f"rowcount:{datastore_id}:{table_name}"
    
    count = cache.get(cache_key)
    if count is None:
        with sqlite_connection(db_path) as conn:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            ).fetchone()[0]
        cache.set(cache_key, count, timeout=3600)
    
    return count
```

---

## Cache Invalidation

### Invalidate on Data Modification

```python
def _is_modifying_sql(sql_statements):
    """Check if SQL modifies data"""
    if isinstance(sql_statements, str):
        sql_statements = [sql_statements]
    
    modifying = ['INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER']
    
    for sql in sql_statements or []:
        if any(sql.strip().upper().startswith(kw) for kw in modifying):
            return True
    return False

def invalidate_datastore_cache(datastore_id):
    """Clear all cached data for a datastore"""
    patterns = [
        f"query:{datastore_id}:*",
        f"metadata:{datastore_id}:*",
        f"rowcount:{datastore_id}:*",
    ]
    
    for pattern in patterns:
        cache.delete_pattern(pattern)
    
    logger.info(f"Invalidated cache for datastore {datastore_id}")
```

### Django Signals for Auto-Invalidation

```python
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

@receiver([post_save, post_delete], sender=TableProfile)
def invalidate_table_cache(sender, instance, **kwargs):
    cache_key = f"metadata:{instance.datastore_id}:{instance.table_name}"
    cache.delete(cache_key)

@receiver([post_save, post_delete], sender=DataStore)
def invalidate_datastore_list(sender, instance, **kwargs):
    cache.delete("all_datastores")
```

---

## Monitoring & Debugging

### Redis CLI Commands

```bash
# Connect to Redis
redis-cli

# View all keys
KEYS *

# View keys with prefix
KEYS dbai:*

# Get value
GET dbai:1:query:abc123

# Delete key
DEL dbai:1:query:abc123

# View stats
INFO stats

# Monitor live commands
MONITOR

# Memory usage
INFO memory

# Clear all (DANGEROUS!)
FLUSHDB
```

### Python Monitoring

```python
def get_cache_stats():
    """Get Redis cache statistics"""
    import redis
    r = redis.Redis(host='127.0.0.1', port=6379, db=1)
    
    info = r.info('stats')
    memory = r.info('memory')
    
    hits = info.get('keyspace_hits', 0)
    misses = info.get('keyspace_misses', 0)
    total = hits + misses
    
    return {
        'total_keys': r.dbsize(),
        'hits': hits,
        'misses': misses,
        'hit_rate': f"{(hits / max(total, 1)) * 100:.1f}%",
        'memory_used': memory.get('used_memory_human', 'N/A'),
        'connected_clients': info.get('connected_clients', 0),
    }
```

### Logging Cache Operations

```python
import logging

logger = logging.getLogger('cache')

def cache_get_with_logging(key):
    value = cache.get(key)
    if value is None:
        logger.debug(f"MISS: {key}")
    else:
        logger.debug(f"HIT: {key}")
    return value
```

---

## Best Practices

### 1. Key Naming Convention

```python
# Good: Hierarchical, descriptive
"dbai:query:{datastore_id}:{hash}"
"dbai:metadata:{datastore_id}:{table_name}"
"dbai:user:{user_id}:preferences"

# Bad: Unclear, flat
"q_123"
"data"
"cache1"
```

### 2. TTL Guidelines

| Data Type | TTL | Reason |
|-----------|-----|--------|
| Live metrics | 60s | Frequently changing |
| Query results | 600s (10 min) | Balance freshness/speed |
| Table metadata | 3600s (1 hour) | Rarely changes |
| Schema info | 86400s (24 hours) | Very stable |

### 3. Error Handling

```python
def safe_cache_get(key, default=None):
    try:
        return cache.get(key, default)
    except Exception as e:
        logger.warning(f"Cache error: {e}")
        return default

def safe_cache_set(key, value, timeout=300):
    try:
        cache.set(key, value, timeout=timeout)
    except Exception as e:
        logger.warning(f"Cache error: {e}")
```

### 4. Avoid Cache Stampede

```python
import time
from django.core.cache import cache

def get_with_lock(key, generate_func, timeout=300):
    """Prevent multiple processes from regenerating same cache"""
    value = cache.get(key)
    
    if value is None:
        lock_key = f"{key}:lock"
        
        # Try to acquire lock
        if cache.add(lock_key, "1", timeout=10):
            try:
                value = generate_func()
                cache.set(key, value, timeout=timeout)
            finally:
                cache.delete(lock_key)
        else:
            # Another process is generating, wait
            time.sleep(0.5)
            value = cache.get(key)
    
    return value
```

---

## Troubleshooting

### Issue: Connection Refused

```
redis.exceptions.ConnectionError: Connection refused
```

**Solutions:**
1. Check if Redis is running:
   ```bash
   docker ps  # For Docker
   redis-cli ping  # For local
   ```

2. Check port:
   ```bash
   netstat -an | findstr 6379  # Windows
   ```

3. Check firewall settings

### Issue: WSL Connection Failed

**Solution:** Use WSL IP instead of localhost:

```bash
# Get WSL IP
wsl hostname -I
# Returns: 172.30.240.17

# Update settings.py
'LOCATION': 'redis://172.30.240.17:6379/1',
```

### Issue: Cache Not Working (Returns None)

**Debug steps:**
```python
from django.core.cache import cache

# Test basic operations
cache.set('test', 'value', timeout=60)
print(cache.get('test'))  # Should print: value

# Check Redis directly
import redis
r = redis.Redis(host='127.0.0.1', port=6379, db=1)
print(r.ping())  # Should print: True
```

### Issue: Keys Not Expiring

**Check Redis maxmemory policy:**
```bash
redis-cli CONFIG GET maxmemory-policy
# Should be: allkeys-lru or volatile-lru
```

---

## Quick Reference

### Common Commands

```python
from django.core.cache import cache

# Basic operations
cache.set('key', 'value', timeout=300)
cache.get('key')  # Returns value or None
cache.get('key', 'default')  # Returns default if not found
cache.delete('key')

# Multiple keys
cache.set_many({'k1': 'v1', 'k2': 'v2'})
cache.get_many(['k1', 'k2'])
cache.delete_many(['k1', 'k2'])

# Increment/Decrement
cache.set('counter', 0)
cache.incr('counter')  # Returns 1
cache.decr('counter')  # Returns 0

# Check existence
cache.has_key('key')  # Returns True/False

# Clear all
cache.clear()  # DANGEROUS!
```

### Connection String Format

```
redis://[[username:]password@]host[:port][/database]

Examples:
redis://localhost:6379/0
redis://:mypassword@localhost:6379/1
redis://user:pass@redis.example.com:6380/2
rediss://user:pass@redis.example.com:6380/0  # SSL
```

---

**Next:** See `SCALABILITY_ARCHITECTURE_PLAN.md` for full system architecture
