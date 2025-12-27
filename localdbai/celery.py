"""
Celery Configuration for LocalDB AI

This module configures Celery for async background task processing.
Heavy operations like database indexing, schema scanning, and large query
execution are offloaded to Celery workers to avoid blocking the web thread.

Usage:
    from localdbai.celery import app
    
    # Call a task asynchronously
    from localdbai.ingest.tasks import index_datastore_task
    index_datastore_task.delay(datastore_id)
"""

import os
from celery import Celery
from django.conf import settings

# Set default Django settings module for Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')

# Create Celery app
app = Celery('localdbai')

# Load config from Django settings with namespace CELERY_
app.config_from_object('django.conf:settings', namespace='CELERY')

# Celery Configuration Options
app.conf.update(
    # ===========================================================================
    # BROKER & BACKEND
    # ===========================================================================
    # Redis broker (same instance used for caching)
    broker_url=os.getenv('CELERY_BROKER_URL', os.getenv('REDIS_URL', 'redis://localhost:6379/0')),
    
    # Store task results in Redis (useful for tracking task status)
    result_backend=os.getenv('CELERY_RESULT_BACKEND', os.getenv('REDIS_URL', 'redis://localhost:6379/0')),
    
    # ===========================================================================
    # TASK SETTINGS
    # ===========================================================================
    # Accept JSON only (safer, more portable)
    accept_content=['json'],
    task_serializer='json',
    result_serializer='json',
    
    # Timezone configuration (use Django's timezone)
    timezone='UTC',
    enable_utc=True,
    
    # Task acknowledgment settings
    task_acks_late=True,  # Acknowledge task AFTER execution (safer)
    task_reject_on_worker_lost=True,  # Reject task if worker crashes
    
    # Result expiry (24 hours)
    result_expires=86400,
    
    # ===========================================================================
    # WORKER SETTINGS
    # ===========================================================================
    # Limit prefetch to 1 for fair task distribution with heavy tasks
    worker_prefetch_multiplier=1,
    
    # Max tasks per worker child before restart (memory leak prevention)
    worker_max_tasks_per_child=100,
    
    # Disable rate limits by default (we handle this differently)
    worker_disable_rate_limits=True,
    
    # ===========================================================================
    # TASK ROUTING
    # ===========================================================================
    # Define task queues for different priority levels
    task_queues={
        'default': {'exchange': 'default', 'routing_key': 'default'},
        'indexing': {'exchange': 'indexing', 'routing_key': 'indexing'},
        'queries': {'exchange': 'queries', 'routing_key': 'queries'},
    },
    
    # Default queue for tasks without explicit queue
    task_default_queue='default',
    
    # ===========================================================================
    # TASK TIMEOUTS & RETRIES
    # ===========================================================================
    # Default task time limit (10 minutes)
    task_time_limit=600,
    
    # Soft time limit (sends exception before hard kill)
    task_soft_time_limit=540,
    
    # Default retry settings
    task_default_retry_delay=60,  # 1 minute
    task_max_retries=3,
    
    # ===========================================================================
    # MONITORING & EVENTS
    # ===========================================================================
    worker_send_task_events=True,  # Enable task events for monitoring
    task_send_sent_event=True,     # Track when tasks are sent
)

# Auto-discover tasks from all installed Django apps
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery connectivity."""
    print(f'Request: {self.request!r}')
    return {'status': 'ok', 'message': 'Celery is working!'}
