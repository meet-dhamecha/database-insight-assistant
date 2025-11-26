# ⚡ Celery Implementation Guide for Database Insight Assistant

**Version:** 1.0  
**Purpose:** Complete guide to implement background task processing with Celery  
**Estimated Time:** 6-8 hours

---

## 📋 Table of Contents

1. [What is Celery?](#what-is-celery)
2. [Installation & Setup](#installation--setup)
3. [Configuration](#configuration)
4. [Creating Tasks](#creating-tasks)
5. [Task Execution](#task-execution)
6. [Monitoring & Management](#monitoring--management)
7. [Advanced Features](#advanced-features)
8. [Production Deployment](#production-deployment)

---

## What is Celery?

### The Problem

**Synchronous Processing (Current):**
```python
def upload_file(request):
    file = request.FILES['file']
    
    # User waits for ALL of this to complete
    convert_to_sqlite(file)      # 30 seconds
    generate_embeddings()         # 2 minutes
    analyze_quality()             # 1 minute
    send_notification()           # 5 seconds
    
    return Response("Done!")  # After 3.5 minutes!
```

**User Experience:**
- ⏳ Stares at loading spinner for 3.5 minutes
- ❌ Browser might timeout
- ❌ Can't do anything else
- ❌ If process fails halfway, all progress lost

### The Solution: Celery

**Asynchronous Processing:**
```python
def upload_file(request):
    file = request.FILES['file']
    
    # Start background task
    process_file_task.delay(file.path)
    
    return Response("Processing started!")  # Instant!

# Background worker handles this
@shared_task
def process_file_task(file_path):
    convert_to_sqlite(file_path)
    generate_embeddings()
    analyze_quality()
    send_notification()
```

**User Experience:**
- ✅ Instant response
- ✅ Can continue using the app
- ✅ Progress updates via WebSocket/polling
- ✅ Retry on failure

### How Celery Works

```
┌──────────────┐
│   Django     │  1. User uploads file
│   Web App    │  2. Create task: process_file.delay()
└──────┬───────┘  3. Return immediately
       │
       │ 4. Send task to broker
       ▼
┌──────────────┐
│    Redis     │  5. Task queue
│   (Broker)   │     (Message: "Process file X")
└──────┬───────┘
       │
       │ 6. Worker fetches task
       ▼
┌──────────────┐
│   Celery     │  7. Execute: convert → embed → analyze
│   Worker     │  8. Store result in Redis
└──────────────┘
       │
       │ 9. Django polls for result
       ▼
┌──────────────┐
│   Browser    │  10. Show "Processing complete!"
└──────────────┘
```

---

## Installation & Setup

### Step 1: Install Packages

```bash
# Install Celery and Redis
pip install celery redis

# For Windows, also install eventlet
pip install eventlet

# Update requirements.txt
pip freeze > requirements.txt
```

**Add to `requirements.txt`:**
```txt
celery==5.3.4
redis==5.0.1
eventlet==0.33.3  # Windows only
```

### Step 2: Create Celery App

**Create `localdbai/celery.py`:**

```python
"""
Celery configuration for localdbai project.
"""
import os
from celery import Celery

# Set default Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')

# Create Celery app
app = Celery('localdbai')

# Load configuration from Django settings
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks in all installed apps
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task to test Celery setup"""
    print(f'Request: {self.request!r}')
```

**Update `localdbai/__init__.py`:**

```python
# This will make sure the app is always imported when
# Django starts so that shared_task will use this app.
from .celery import app as celery_app

__all__ = ('celery_app',)
```

### Step 3: Configure Django Settings

**Update `localdbai/settings.py`:**

```python
# ========================================
# CELERY CONFIGURATION
# ========================================

# Broker settings (Redis)
CELERY_BROKER_URL = 'redis://localhost:6379/0'
CELERY_RESULT_BACKEND = 'redis://localhost:6379/0'

# Task serialization
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'

# Timezone
CELERY_TIMEZONE = 'UTC'
CELERY_ENABLE_UTC = True

# Task execution settings
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes max
CELERY_TASK_SOFT_TIME_LIMIT = 25 * 60  # Soft limit at 25 minutes

# Result backend settings
CELERY_RESULT_EXPIRES = 3600  # Results expire after 1 hour
CELERY_RESULT_PERSISTENT = True

# Worker settings
CELERY_WORKER_PREFETCH_MULTIPLIER = 4
CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000  # Restart worker after 1000 tasks

# Task routing (optional - for multiple queues)
CELERY_TASK_ROUTES = {
    'localdbai.ingest.tasks.process_uploaded_file': {'queue': 'high_priority'},
    'localdbai.ingest.tasks.generate_report': {'queue': 'low_priority'},
}

# Logging
CELERY_WORKER_LOG_FORMAT = '[%(asctime)s: %(levelname)s/%(processName)s] %(message)s'
CELERY_WORKER_TASK_LOG_FORMAT = '[%(asctime)s: %(levelname)s/%(processName)s] [%(task_name)s(%(task_id)s)] %(message)s'
```

### Step 4: Verify Setup

**Test Celery configuration:**

```bash
# Check Celery can find your app
celery -A localdbai inspect active

# Should show: "Error: No nodes replied within time constraint"
# This is OK - means Celery is configured but no workers running
```

---

## Configuration

### Redis as Message Broker

**Why Redis?**
- ✅ Fast (in-memory)
- ✅ Simple to set up
- ✅ Can also store results
- ✅ Already using for caching

**Start Redis:**
```bash
# Linux
sudo service redis-server start

# Windows (WSL)
wsl
sudo service redis-server start

# Docker
docker run -d -p 6379:6379 redis
```

**Test Redis connection:**
```bash
redis-cli ping
# Should return: PONG
```

### Alternative Brokers

**RabbitMQ (More features, more complex):**
```python
CELERY_BROKER_URL = 'amqp://guest:guest@localhost:5672//'
```

**Amazon SQS (Cloud):**
```python
CELERY_BROKER_URL = 'sqs://aws_access_key:aws_secret_key@'
```

---

## Creating Tasks

### Basic Task Structure

**Create `localdbai/ingest/tasks.py`:**

```python
from celery import shared_task
from celery.utils.log import get_task_logger
import time

logger = get_task_logger(__name__)

@shared_task(name='hello_world')
def hello_world():
    """Simple test task"""
    logger.info("Hello from Celery!")
    return "Task completed"

@shared_task(name='add_numbers')
def add_numbers(x, y):
    """Task with parameters"""
    result = x + y
    logger.info(f"Adding {x} + {y} = {result}")
    return result

@shared_task(name='slow_task', bind=True)
def slow_task(self, duration=10):
    """Task with progress tracking"""
    for i in range(duration):
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'current': i, 'total': duration}
        )
        time.sleep(1)
    
    return {'status': 'completed', 'result': duration}
```

### Task for File Processing

**Main task for your project:**

```python
from celery import shared_task, group, chain
from celery.utils.log import get_task_logger
from .models import DataStore, TableProfile
from .services.operations import ingest_sqlite
from .services.embedding_manager import EmbeddingManager
from .services.data_profiler import generate_profile
from django.core.cache import cache

logger = get_task_logger(__name__)

@shared_task(name='process_uploaded_file', bind=True)
def process_uploaded_file(self, datastore_id):
    """
    Complete file processing pipeline
    
    Args:
        datastore_id: UUID of the datastore
    
    Returns:
        dict: Processing results
    """
    try:
        logger.info(f"Starting processing for datastore {datastore_id}")
        
        # Update state
        self.update_state(state='PROGRESS', meta={'step': 'Loading datastore', 'progress': 10})
        
        # Get datastore
        datastore = DataStore.objects.get(id=datastore_id)
        db_path = datastore.db_file.path
        
        # Step 1: Ingest and index (if needed)
        self.update_state(state='PROGRESS', meta={'step': 'Indexing database', 'progress': 20})
        logger.info(f"Indexing database: {datastore.name}")
        
        # Already done in upload, but can re-index if needed
        
        # Step 2: Generate embeddings
        self.update_state(state='PROGRESS', meta={'step': 'Generating embeddings', 'progress': 40})
        logger.info("Generating embeddings...")
        
        em = EmbeddingManager()
        embedding_count = em.index_datastore(datastore)
        
        # Step 3: Analyze data quality for all tables
        self.update_state(state='PROGRESS', meta={'step': 'Analyzing data quality', 'progress': 60})
        logger.info("Analyzing data quality...")
        
        tables = TableProfile.objects.filter(datastore=datastore)
        quality_scores = {}
        
        for i, table in enumerate(tables):
            logger.info(f"Analyzing table: {table.table_name}")
            
            # Update progress
            table_progress = 60 + (30 * (i + 1) / len(tables))
            self.update_state(
                state='PROGRESS',
                meta={
                    'step': f'Analyzing {table.table_name}',
                    'progress': int(table_progress)
                }
            )
            
            # Generate quality profile
            quality_data = generate_profile(db_path, table.table_name)
            
            # Update table profile
            table.quality_score = quality_data.get('quality_score', 0)
            table.quality_report = quality_data.get('quality_report', {})
            table.save()
            
            quality_scores[table.table_name] = quality_data.get('quality_score', 0)
        
        # Step 4: Invalidate caches
        self.update_state(state='PROGRESS', meta={'step': 'Updating caches', 'progress': 95})
        cache.delete(f"tables_{datastore_id}")
        cache.delete(f"datastore_{datastore_id}")
        
        # Complete
        logger.info(f"Processing complete for {datastore.name}")
        
        return {
            'status': 'success',
            'datastore_id': str(datastore_id),
            'datastore_name': datastore.name,
            'embedding_count': embedding_count,
            'tables_analyzed': len(tables),
            'quality_scores': quality_scores
        }
    
    except DataStore.DoesNotExist:
        logger.error(f"Datastore not found: {datastore_id}")
        return {
            'status': 'error',
            'error': 'Datastore not found'
        }
    
    except Exception as e:
        logger.error(f"Error processing datastore {datastore_id}: {str(e)}", exc_info=True)
        return {
            'status': 'error',
            'error': str(e)
        }
```

### Task for Report Generation

```python
@shared_task(name='generate_report', bind=True)
def generate_report_task(self, datastore_id, report_type='pdf'):
    """
    Generate and export report
    
    Args:
        datastore_id: UUID of the datastore
        report_type: 'pdf', 'excel', or 'powerpoint'
    """
    try:
        self.update_state(state='PROGRESS', meta={'step': 'Fetching data', 'progress': 20})
        
        datastore = DataStore.objects.get(id=datastore_id)
        
        # Fetch data
        self.update_state(state='PROGRESS', meta={'step': 'Generating report', 'progress': 50})
        
        if report_type == 'pdf':
            report_path = _generate_pdf_report(datastore)
        elif report_type == 'excel':
            report_path = _generate_excel_report(datastore)
        else:
            report_path = _generate_ppt_report(datastore)
        
        self.update_state(state='PROGRESS', meta={'step': 'Finalizing', 'progress': 90})
        
        return {
            'status': 'success',
            'report_path': report_path,
            'report_type': report_type
        }
    
    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        return {'status': 'error', 'error': str(e)}
```

### Scheduled Tasks

```python
from celery import shared_task
from datetime import datetime, timedelta

@shared_task(name='scheduled_data_refresh')
def scheduled_data_refresh():
    """
    Periodic task to refresh data quality metrics
    Runs daily at 2 AM
    """
    logger.info("Starting scheduled data refresh")
    
    # Get all datastores
    datastores = DataStore.objects.all()
    
    for datastore in datastores:
        # Re-analyze quality for each datastore
        process_uploaded_file.delay(str(datastore.id))
    
    logger.info(f"Queued {datastores.count()} datastores for refresh")
    
    return {
        'status': 'success',
        'datastores_queued': datastores.count(),
        'timestamp': datetime.now().isoformat()
    }

@shared_task(name='cleanup_old_logs')
def cleanup_old_logs():
    """
    Delete operation logs older than 30 days
    """
    from .models import OperationLog
    
    cutoff_date = datetime.now() - timedelta(days=30)
    deleted_count, _ = OperationLog.objects.filter(
        created_at__lt=cutoff_date
    ).delete()
    
    logger.info(f"Deleted {deleted_count} old operation logs")
    
    return {
        'status': 'success',
        'deleted_count': deleted_count
    }
```

---

## Task Execution

### Running Tasks

**Start Celery Worker:**

```bash
# Linux/Mac
celery -A localdbai worker --loglevel=info

# Windows (use eventlet pool)
celery -A localdbai worker --loglevel=info --pool=eventlet

# With concurrency (4 worker processes)
celery -A localdbai worker --loglevel=info --concurrency=4

# Specific queue
celery -A localdbai worker --loglevel=info -Q high_priority
```

**Expected output:**
```
 -------------- celery@DESKTOP-ABC123 v5.3.4
---- **** ----- 
--- * ***  * -- Windows-10-10.0.19045-SP0 2025-11-26 15:47:30
-- * - **** --- 
- ** ---------- [config]
- ** ---------- .> app:         localdbai:0x1a2b3c4d5e
- ** ---------- .> transport:   redis://localhost:6379/0
- ** ---------- .> results:     redis://localhost:6379/0
- *** --- * --- .> concurrency: 4 (eventlet)
-- ******* ---- .> task events: OFF
--- ***** ----- 
 -------------- [queues]
                .> celery           exchange=celery(direct) key=celery

[tasks]
  . localdbai.ingest.tasks.process_uploaded_file
  . localdbai.ingest.tasks.generate_report
  . localdbai.ingest.tasks.scheduled_data_refresh

[2025-11-26 15:47:30,123: INFO/MainProcess] Connected to redis://localhost:6379/0
[2025-11-26 15:47:30,456: INFO/MainProcess] mingle: searching for neighbors
[2025-11-26 15:47:31,789: INFO/MainProcess] mingle: all alone
[2025-11-26 15:47:31,890: INFO/MainProcess] celery@DESKTOP-ABC123 ready.
```

### Calling Tasks from Django

**In your views:**

```python
from .tasks import process_uploaded_file, generate_report_task

# Method 1: delay() - Simple
class DataStoreUploadView(APIView):
    def post(self, request):
        serializer = DataStoreSerializer(data=request.data)
        if serializer.is_valid():
            datastore = serializer.save()
            
            # Start background task
            task = process_uploaded_file.delay(str(datastore.id))
            
            return Response({
                'id': datastore.id,
                'name': datastore.name,
                'status': 'processing',
                'task_id': task.id
            }, status=201)
        
        return Response(serializer.errors, status=400)

# Method 2: apply_async() - Advanced
class GenerateReportView(APIView):
    def post(self, request, datastore_id):
        report_type = request.data.get('report_type', 'pdf')
        
        # Schedule task with options
        task = generate_report_task.apply_async(
            args=[str(datastore_id), report_type],
            countdown=10,  # Start after 10 seconds
            expires=3600,  # Expire if not started within 1 hour
            retry=True,
            retry_policy={
                'max_retries': 3,
                'interval_start': 0,
                'interval_step': 0.2,
                'interval_max': 0.2,
            }
        )
        
        return Response({
            'task_id': task.id,
            'status': 'queued'
        })
```

### Checking Task Status

**Create API endpoint:**

```python
from celery.result import AsyncResult

class TaskStatusView(APIView):
    def get(self, request, task_id):
        task = AsyncResult(task_id)
        
        response = {
            'task_id': task_id,
            'state': task.state,
            'ready': task.ready(),
            'successful': task.successful() if task.ready() else None,
        }
        
        if task.state == 'PENDING':
            response['status'] = 'Task is waiting to start'
        elif task.state == 'STARTED':
            response['status'] = 'Task has started'
        elif task.state == 'PROGRESS':
            response['status'] = 'Task is in progress'
            response['progress'] = task.info.get('progress', 0)
            response['step'] = task.info.get('step', '')
        elif task.state == 'SUCCESS':
            response['status'] = 'Task completed successfully'
            response['result'] = task.result
        elif task.state == 'FAILURE':
            response['status'] = 'Task failed'
            response['error'] = str(task.info)
        
        return Response(response)
```

**Frontend polling:**

```javascript
function pollTaskStatus(taskId) {
    const checkStatus = () => {
        fetch(`/api/tasks/${taskId}/status/`)
            .then(res => res.json())
            .then(data => {
                console.log(`Task ${data.state}: ${data.progress || 0}%`);
                
                if (data.state === 'SUCCESS') {
                    console.log('Task completed!', data.result);
                    showSuccess(data.result);
                } else if (data.state === 'FAILURE') {
                    console.error('Task failed:', data.error);
                    showError(data.error);
                } else if (data.state === 'PROGRESS') {
                    updateProgressBar(data.progress);
                    updateStatusText(data.step);
                    setTimeout(checkStatus, 2000);  // Check again in 2 seconds
                } else {
                    setTimeout(checkStatus, 2000);
                }
            });
    };
    
    checkStatus();
}

// Usage
const taskId = 'abc-123-def-456';
pollTaskStatus(taskId);
```

---

## Monitoring & Management

### Celery Flower (Web UI)

**Install:**
```bash
pip install flower
```

**Start Flower:**
```bash
celery -A localdbai flower --port=5555
```

**Access:** http://localhost:5555

**Features:**
- 📊 Real-time task monitoring
- 📈 Task statistics and graphs
- 🔍 Task history and details
- ⚙️ Worker management
- 📉 Performance metrics

### Command Line Monitoring

```bash
# List active tasks
celery -A localdbai inspect active

# List scheduled tasks
celery -A localdbai inspect scheduled

# List registered tasks
celery -A localdbai inspect registered

# Worker statistics
celery -A localdbai inspect stats

# Revoke a task
celery -A localdbai revoke <task-id>

# Purge all tasks
celery -A localdbai purge
```

### Logging

**Configure logging in `settings.py`:**

```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file': {
            'class': 'logging.FileHandler',
            'filename': 'celery.log',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'celery': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
        },
        'localdbai.ingest.tasks': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
        },
    },
}
```

---

## Advanced Features

### Task Chaining

**Execute tasks in sequence:**

```python
from celery import chain

# Task 1 → Task 2 → Task 3
workflow = chain(
    convert_file.s(file_path),
    index_database.s(),
    analyze_quality.s()
)

result = workflow.apply_async()
```

### Task Groups

**Execute tasks in parallel:**

```python
from celery import group

# Process multiple datastores simultaneously
job = group(
    process_uploaded_file.s(ds_id)
    for ds_id in datastore_ids
)

result = job.apply_async()
```

### Task Chords

**Parallel execution + callback:**

```python
from celery import chord

# Process all tables, then send summary email
job = chord(
    analyze_table.s(table_id) for table_id in table_ids
)(send_summary_email.s())

result = job.apply_async()
```

### Retry Logic

```python
@shared_task(bind=True, max_retries=3)
def unreliable_task(self, data):
    try:
        # Attempt operation
        result = external_api_call(data)
        return result
    except Exception as exc:
        # Retry with exponential backoff
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
```

### Periodic Tasks (Celery Beat)

**Install:**
```bash
pip install django-celery-beat
```

**Configure:**

```python
# settings.py
INSTALLED_APPS += ['django_celery_beat']

from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    # Run every day at 2 AM
    'refresh-data-quality-daily': {
        'task': 'scheduled_data_refresh',
        'schedule': crontab(hour=2, minute=0),
    },
    
    # Run every Sunday at 3 AM
    'cleanup-old-logs-weekly': {
        'task': 'cleanup_old_logs',
        'schedule': crontab(hour=3, minute=0, day_of_week=0),
    },
    
    # Run every 5 minutes
    'check-system-health': {
        'task': 'check_system_health',
        'schedule': crontab(minute='*/5'),
    },
}
```

**Run migrations:**
```bash
python manage.py migrate django_celery_beat
```

**Start beat scheduler:**
```bash
celery -A localdbai beat --loglevel=info
```

---

## Production Deployment

### Supervisor Configuration

**Install Supervisor:**
```bash
sudo apt install supervisor
```

**Create `/etc/supervisor/conf.d/celery.conf`:**

```ini
[program:celery-worker]
command=/path/to/venv/bin/celery -A localdbai worker --loglevel=info
directory=/path/to/project
user=www-data
numprocs=1
stdout_logfile=/var/log/celery/worker.log
stderr_logfile=/var/log/celery/worker_error.log
autostart=true
autorestart=true
startsecs=10
stopwaitsecs=600

[program:celery-beat]
command=/path/to/venv/bin/celery -A localdbai beat --loglevel=info
directory=/path/to/project
user=www-data
numprocs=1
stdout_logfile=/var/log/celery/beat.log
stderr_logfile=/var/log/celery/beat_error.log
autostart=true
autorestart=true
startsecs=10
```

**Start services:**
```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start celery-worker
sudo supervisorctl start celery-beat
```

### Systemd Service

**Create `/etc/systemd/system/celery.service`:**

```ini
[Unit]
Description=Celery Service
After=network.target

[Service]
Type=forking
User=www-data
Group=www-data
WorkingDirectory=/path/to/project
ExecStart=/path/to/venv/bin/celery -A localdbai worker --loglevel=info --detach
ExecStop=/path/to/venv/bin/celery -A localdbai control shutdown

[Install]
WantedBy=multi-user.target
```

**Enable and start:**
```bash
sudo systemctl enable celery
sudo systemctl start celery
sudo systemctl status celery
```

---

## Best Practices

### 1. Task Design

```python
# ✅ Good: Small, focused tasks
@shared_task
def send_email(to, subject, body):
    # Single responsibility
    pass

# ❌ Bad: Monolithic tasks
@shared_task
def do_everything():
    # Too many responsibilities
    pass
```

### 2. Idempotency

```python
# ✅ Good: Can run multiple times safely
@shared_task
def update_quality_score(table_id):
    table = TableProfile.objects.get(id=table_id)
    score = calculate_score(table)
    table.quality_score = score
    table.save()

# ❌ Bad: Running twice causes issues
@shared_task
def increment_counter(table_id):
    table = TableProfile.objects.get(id=table_id)
    table.counter += 1  # Running twice = wrong count
    table.save()
```

### 3. Error Handling

```python
@shared_task(bind=True, max_retries=3)
def robust_task(self, data):
    try:
        # Main logic
        result = process_data(data)
        return result
    except TemporaryError as exc:
        # Retry on temporary errors
        raise self.retry(exc=exc, countdown=60)
    except PermanentError as exc:
        # Log and fail on permanent errors
        logger.error(f"Permanent error: {exc}")
        return {'status': 'failed', 'error': str(exc)}
```

### 4. Resource Management

```python
@shared_task
def process_large_file(file_path):
    # ✅ Good: Use context managers
    with open(file_path, 'r') as f:
        data = f.read()
    
    # Process data
    result = process(data)
    
    # ✅ Good: Clean up
    os.remove(file_path)
    
    return result
```

---

## Troubleshooting

### Worker Not Starting

```bash
# Check Redis is running
redis-cli ping

# Check for errors
celery -A localdbai worker --loglevel=debug

# Check Python path
python -c "import localdbai; print(localdbai.__file__)"
```

### Tasks Not Executing

```bash
# Check worker is consuming tasks
celery -A localdbai inspect active

# Check task is registered
celery -A localdbai inspect registered

# Purge queue and retry
celery -A localdbai purge
```

### Memory Issues

```python
# Limit worker memory
celery -A localdbai worker --max-memory-per-child=200000  # 200MB

# Restart worker after N tasks
celery -A localdbai worker --max-tasks-per-child=100
```

---

## Performance Metrics

### Expected Improvements

| Operation | Synchronous | Async (Celery) | User Experience |
|-----------|-------------|----------------|-----------------|
| File Upload | 3-5 min wait | Instant response | ✅ Much better |
| Quality Analysis | 1-2 min wait | Background | ✅ No waiting |
| Report Generation | 30 sec wait | Background | ✅ Can continue working |

---

## Next Steps

1. ✅ Install Celery and Redis
2. ✅ Configure Django
3. ✅ Create tasks for file processing
4. ✅ Update views to use async tasks
5. ✅ Add progress tracking
6. ✅ Set up monitoring (Flower)
7. ✅ Configure periodic tasks (Celery Beat)

**Estimated Development Time:** 6-8 hours  
**Impact:** Significantly better user experience

---

**Related Guides:**
- [REDIS_IMPLEMENTATION_GUIDE.md](REDIS_IMPLEMENTATION_GUIDE.md)
- [DATA_PIPELINES_GUIDE.md](DATA_PIPELINES_GUIDE.md)
