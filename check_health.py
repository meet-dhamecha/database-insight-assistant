#!/usr/bin/env python
"""
Quick health check script for LocalDB AI services.
Run this to verify all services are working correctly.
"""

import sys
import os

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')

import django
django.setup()

def check_redis():
    """Check Redis connection"""
    try:
        from django.core.cache import cache
        cache.set('health_check', 'ok', timeout=10)
        result = cache.get('health_check')
        if result == 'ok':
            print("✅ Redis: Connected")
            return True
        else:
            print("❌ Redis: Connection failed")
            return False
    except Exception as e:
        print(f"❌ Redis: Error - {e}")
        return False

def check_celery():
    """Check Celery worker connection"""
    try:
        from localdbai.celery import app
        inspector = app.control.inspect()
        stats = inspector.stats()
        
        if stats:
            worker_count = len(stats)
            print(f"✅ Celery: {worker_count} worker(s) active")
            for worker_name, worker_stats in stats.items():
                print(f"   - {worker_name}")
            return True
        else:
            print("❌ Celery: No workers found")
            return False
    except Exception as e:
        print(f"❌ Celery: Error - {e}")
        return False

def check_qdrant():
    """Check Qdrant connection"""
    try:
        from localdbai.ingest.services.embedding_manager import embedding_manager
        
        # Try to connect and list collections
        collections = embedding_manager.client.get_collections()
        print(f"✅ Qdrant: Connected ({len(collections.collections)} collections)")
        return True
    except Exception as e:
        print(f"❌ Qdrant: Error - {e}")
        return False

def check_database():
    """Check Django database connection"""
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        print("✅ Django Database: Connected")
        return True
    except Exception as e:
        print(f"❌ Django Database: Error - {e}")
        return False

def main():
    print("=" * 60)
    print("LocalDB AI Health Check")
    print("=" * 60)
    print()
    
    results = {
        'Database': check_database(),
        'Redis': check_redis(),
        'Celery': check_celery(),
        'Qdrant': check_qdrant(),
    }
    
    print()
    print("=" * 60)
    print("Summary")
    print("=" * 60)
    
    all_healthy = all(results.values())
    
    if all_healthy:
        print("✅ All services are healthy!")
        print()
        print("You can now upload files:")
        print("  1. Go to http://localhost:8000/")
        print("  2. Drag & drop a SQLite file")
        print("  3. Qdrant indexing will happen automatically")
        sys.exit(0)
    else:
        print("❌ Some services are unhealthy")
        print()
        print("Failed services:")
        for service, healthy in results.items():
            if not healthy:
                print(f"  - {service}")
        print()
        print("Try restarting services:")
        print("  docker-compose restart")
        sys.exit(1)

if __name__ == '__main__':
    main()
