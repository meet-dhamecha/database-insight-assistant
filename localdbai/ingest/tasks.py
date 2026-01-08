"""
Celery Tasks for LocalDB AI

This module contains all async background tasks for heavy operations:
- Database indexing (Qdrant vector embeddings)
- Schema scanning for online databases
- Large query execution
- Data profiling

All tasks include PROGRESS TRACKING via Celery's update_state() method.
Progress can be polled via GET /api/tasks/{task_id}/status/

Usage:
    from localdbai.ingest.tasks import index_datastore_task
    
    # Option 1: Fire and forget
    result = index_datastore_task.delay(datastore_id)
    
    # Option 2: Poll for progress
    from celery.result import AsyncResult
    result = AsyncResult(task_id)
    if result.state == 'PROGRESS':
        print(result.info)  # {'current': 5, 'total': 10, 'step': 'Indexing tables...'}
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Callable, Dict, Optional
from uuid import UUID

from celery import shared_task, current_task
from celery.result import AsyncResult
from django.db import close_old_connections, connection
from django.utils import timezone

logger = logging.getLogger(__name__)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def ensure_db_connection():
    """
    Ensure database connection is fresh for the worker process.
    
    Critical for handling multiple simultaneous uploads:
    - Closes stale connections that might hold locks
    - Retries connection establishment
    - Prevents SQLite database locking issues
    """
    import time
    
    # Always close old connections first (prevents lock issues)
    close_old_connections()
    
    # Try to establish connection with retry logic
    max_retries = 3
    for attempt in range(max_retries):
        try:
            connection.ensure_connection()
            logger.debug(f"Database connection established (attempt {attempt + 1})")
            return
        except Exception as e:
            logger.warning(f"Database connection attempt {attempt + 1}/{max_retries} failed: {e}")
            close_old_connections()
            if attempt < max_retries - 1:
                time.sleep(0.5 * (attempt + 1))  # Exponential backoff
            else:
                logger.error(f"Failed to establish database connection after {max_retries} attempts")
                raise


def get_task_status(task_id: str) -> Dict[str, Any]:
    """
    Get the detailed status of a Celery task by its ID.
    
    Returns progress info for running tasks and results for completed tasks.
    """
    result = AsyncResult(task_id)
    
    response = {
        'task_id': task_id,
        'status': result.status,
        'ready': result.ready(),
        'successful': result.successful() if result.ready() else None,
    }
    
    # Include progress info for running tasks
    if result.state == 'PROGRESS':
        info = result.info or {}
        response['progress'] = {
            'current': info.get('current', 0),
            'total': info.get('total', 0),
            'percent': info.get('percent', 0),
            'step': info.get('step', ''),
            'message': info.get('message', ''),
            'details': info.get('details', {}),
        }
    elif result.ready():
        if result.successful():
            response['result'] = result.result
        else:
            response['error'] = str(result.result)
    
    return response


class ProgressTracker:
    """
    Helper class for tracking and reporting task progress.
    
    Usage:
        tracker = ProgressTracker(task=self, total=100, step="Processing")
        for i, item in enumerate(items):
            tracker.update(i + 1, message=f"Processing {item}")
    """
    
    def __init__(
        self, 
        task, 
        total: int, 
        step: str = "Processing",
        datastore_id: str = None,
        datastore_name: str = None,
    ):
        self.task = task
        self.total = total
        self.step = step
        self.datastore_id = datastore_id
        self.datastore_name = datastore_name
        self.current = 0
        self.started_at = datetime.now()
    
    def update(
        self, 
        current: int = None, 
        step: str = None, 
        message: str = "", 
        details: dict = None
    ):
        """Update task progress."""
        if current is not None:
            self.current = current
        else:
            self.current += 1
        
        if step:
            self.step = step
        
        percent = int((self.current / self.total) * 100) if self.total > 0 else 0
        
        # Calculate ETA
        elapsed = (datetime.now() - self.started_at).total_seconds()
        if self.current > 0 and percent < 100:
            rate = elapsed / self.current
            remaining = rate * (self.total - self.current)
            eta_seconds = int(remaining)
        else:
            eta_seconds = 0
        
        progress_info = {
            'current': self.current,
            'total': self.total,
            'percent': percent,
            'step': self.step,
            'message': message or f"{self.step} ({self.current}/{self.total})",
            'eta_seconds': eta_seconds,
            'details': details or {},
        }
        
        if self.datastore_id:
            progress_info['datastore_id'] = self.datastore_id
        if self.datastore_name:
            progress_info['datastore_name'] = self.datastore_name
        
        # Update Celery task state
        self.task.update_state(state='PROGRESS', meta=progress_info)
        
        # Also log progress
        logger.info(f"[PROGRESS] {percent}% - {self.step}: {message or ''}")
    
    def complete(self, message: str = "Completed"):
        """Mark task as complete in progress."""
        self.update(self.total, step="Complete", message=message)


# =============================================================================
# INDEXING TASKS WITH PROGRESS
# =============================================================================

@shared_task(
    bind=True,
    name='ingest.index_datastore',
    queue='indexing',
    max_retries=3,
    default_retry_delay=60,
    time_limit=1800,  # 30 minutes max
    soft_time_limit=1700,
)
def index_datastore_task(self, datastore_id: str) -> Dict[str, Any]:
    """
    Index a local SQLite datastore into Qdrant for semantic search.
    
    Reports progress:
    - Step 1: Scanning database schema
    - Step 2: Profiling each table (1/N, 2/N, ...)
    - Step 3: Generating embeddings
    - Step 4: Storing in Qdrant
    
    Args:
        datastore_id: UUID of the DataStore to index
        
    Returns:
        Dict with indexing results and statistics
    """
    from pathlib import Path
    from .models import DataStore
    from .services.operations import _index_datastore_with_progress
    
    logger.info(f"[CELERY] Starting datastore indexing: {datastore_id}")
    
    # Ensure fresh DB connection in worker
    ensure_db_connection()
    
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        
        if not datastore.db_file:
            raise ValueError(f"DataStore {datastore_id} has no database file")
        
        db_path = Path(datastore.db_file.path)
        
        if not db_path.exists():
            raise FileNotFoundError(f"Database file not found: {db_path}")
        
        # Update status to indexing
        datastore.metadata = datastore.metadata or {}
        datastore.metadata['indexing_status'] = 'in_progress'
        datastore.metadata['indexing_started_at'] = datetime.now().isoformat()
        datastore.metadata['celery_task_id'] = self.request.id
        datastore.save(update_fields=['metadata'])
        
        # Create progress callback
        def progress_callback(current: int, total: int, step: str, message: str = "", details: dict = None):
            percent = int((current / total) * 100) if total > 0 else 0
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': current,
                    'total': total,
                    'percent': percent,
                    'step': step,
                    'message': message,
                    'datastore_id': str(datastore_id),
                    'datastore_name': datastore.name,
                    'details': details or {},
                }
            )
        
        # Initial progress
        progress_callback(0, 100, "Starting", "Initializing indexing process...")
        
        # Perform indexing with progress tracking
        result = _index_datastore_with_progress(datastore, db_path, progress_callback)
        
        # Update status to complete
        ensure_db_connection()
        datastore.refresh_from_db()
        datastore.metadata = datastore.metadata or {}
        datastore.metadata['indexing_status'] = 'completed'
        datastore.metadata['indexing_completed_at'] = datetime.now().isoformat()
        datastore.metadata['indexed_by'] = 'celery'
        datastore.metadata['tables_indexed'] = result.get('tables_count', 0)
        datastore.save(update_fields=['metadata'])
        
        logger.info(f"[CELERY] ✅ Datastore indexed successfully: {datastore_id}")
        
        return {
            'success': True,
            'datastore_id': str(datastore_id),
            'datastore_name': datastore.name,
            'tables_count': result.get('tables_count', 0),
            'indexed_at': datetime.now().isoformat(),
        }
        
    except DataStore.DoesNotExist:
        logger.error(f"[CELERY] DataStore not found: {datastore_id}")
        return {
            'success': False,
            'error': f'DataStore not found: {datastore_id}',
        }
        
    except Exception as exc:
        logger.exception(f"[CELERY] Indexing failed for datastore: {datastore_id}")
        
        # Update status to failed
        try:
            ensure_db_connection()
            datastore = DataStore.objects.filter(id=datastore_id).first()
            if datastore:
                datastore.metadata = datastore.metadata or {}
                datastore.metadata['indexing_status'] = 'failed'
                datastore.metadata['indexing_error'] = str(exc)
                datastore.save(update_fields=['metadata'])
        except Exception as e:
            logger.warning(f"Could not update failure status: {e}")
        
        # Retry if retries remaining
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
            'datastore_id': str(datastore_id),
        }


@shared_task(
    bind=True,
    name='ingest.index_online_datastore',
    queue='indexing',
    max_retries=3,
    default_retry_delay=120,
    time_limit=3600,  # 1 hour max for large databases
    soft_time_limit=3500,
)
def index_online_datastore_task(self, datastore_id: str) -> Dict[str, Any]:
    """
    Index an online database (PostgreSQL, MySQL, MSSQL) into Qdrant.
    
    Reports detailed progress for each step:
    - Connecting to database
    - Fetching table list
    - Scanning table schemas (1/N, 2/N, ...)
    - Generating embeddings
    - Storing in Qdrant
    
    Args:
        datastore_id: UUID of the online DataStore to index
        
    Returns:
        Dict with indexing results and statistics
    """
    from .models import DataStore
    from .services.operations import index_online_datastore_with_progress
    
    logger.info(f"[CELERY] Starting online database indexing: {datastore_id}")
    
    ensure_db_connection()
    
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        
        if not datastore.is_online_database:
            raise ValueError(f"DataStore {datastore_id} is not an online database")
        
        # Update status
        datastore.metadata = datastore.metadata or {}
        datastore.metadata['indexing_status'] = 'in_progress'
        datastore.metadata['indexing_started_at'] = datetime.now().isoformat()
        datastore.metadata['celery_task_id'] = self.request.id
        datastore.save(update_fields=['metadata'])
        
        # Create progress callback
        def progress_callback(current: int, total: int, step: str, message: str = "", details: dict = None):
            percent = int((current / total) * 100) if total > 0 else 0
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': current,
                    'total': total,
                    'percent': percent,
                    'step': step,
                    'message': message,
                    'datastore_id': str(datastore_id),
                    'datastore_name': datastore.name,
                    'db_type': datastore.db_type,
                    'details': details or {},
                }
            )
            logger.info(f"[PROGRESS] {percent}% - {step}: {message}")
        
        # Initial progress
        progress_callback(0, 100, "Connecting", "Connecting to database...")
        
        # Perform indexing with progress tracking
        result = index_online_datastore_with_progress(datastore, progress_callback)
        
        # Update status based on result
        ensure_db_connection()
        datastore.refresh_from_db()
        datastore.metadata = datastore.metadata or {}
        
        if result.get('success'):
            datastore.metadata['indexing_status'] = 'completed'
            datastore.metadata['indexing_completed_at'] = datetime.now().isoformat()
            datastore.metadata['indexed_tables'] = result.get('indexed_tables', 0)
            logger.info(f"[CELERY] ✅ Online database indexed: {datastore_id}")
        else:
            datastore.metadata['indexing_status'] = 'partial'
            datastore.metadata['indexing_error'] = result.get('error', 'Unknown error')
            logger.warning(f"[CELERY] ⚠️ Partial indexing for: {datastore_id}")
        
        datastore.metadata['indexed_by'] = 'celery'
        datastore.save(update_fields=['metadata'])
        
        return {
            'success': result.get('success', False),
            'datastore_id': str(datastore_id),
            'datastore_name': datastore.name,
            'indexed_tables': result.get('indexed_tables', 0),
            'total_tables': result.get('total_tables', 0),
            'skipped': result.get('skipped', 0),
            'message': result.get('message', ''),
            'indexed_at': datetime.now().isoformat(),
        }
        
    except DataStore.DoesNotExist:
        logger.error(f"[CELERY] DataStore not found: {datastore_id}")
        return {
            'success': False,
            'error': f'DataStore not found: {datastore_id}',
        }
        
    except Exception as exc:
        logger.exception(f"[CELERY] Online indexing failed: {datastore_id}")
        
        try:
            ensure_db_connection()
            datastore = DataStore.objects.filter(id=datastore_id).first()
            if datastore:
                datastore.metadata = datastore.metadata or {}
                datastore.metadata['indexing_status'] = 'failed'
                datastore.metadata['indexing_error'] = str(exc)
                datastore.save(update_fields=['metadata'])
        except Exception as e:
            logger.warning(f"Could not update failure status: {e}")
        
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
            'datastore_id': str(datastore_id),
        }


@shared_task(
    bind=True,
    name='ingest.reindex_datastore',
    queue='indexing',
    max_retries=2,
    time_limit=1800,
)
def reindex_datastore_task(self, datastore_id: str) -> Dict[str, Any]:
    """
    Re-index an existing datastore after data changes.
    
    This is called after SQL operations that modify data (INSERT, UPDATE, DELETE)
    to keep the vector embeddings in sync with the actual data.
    """
    from pathlib import Path
    from .models import DataStore
    from .services.operations import _index_datastore_with_progress, index_online_datastore_with_progress
    
    logger.info(f"[CELERY] Re-indexing datastore: {datastore_id}")
    
    ensure_db_connection()
    
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        
        # Create progress callback
        def progress_callback(current: int, total: int, step: str, message: str = "", details: dict = None):
            percent = int((current / total) * 100) if total > 0 else 0
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': current,
                    'total': total,
                    'percent': percent,
                    'step': step,
                    'message': message,
                    'datastore_id': str(datastore_id),
                    'datastore_name': datastore.name,
                    'details': details or {},
                }
            )
        
        if datastore.is_online_database:
            # For online databases, use the online indexing function
            result = index_online_datastore_with_progress(datastore, progress_callback)
            return {
                'success': result.get('success', False),
                'type': 'online',
                'indexed_tables': result.get('indexed_tables', 0),
            }
        else:
            # For local SQLite files
            db_path = Path(datastore.db_file.path)
            result = _index_datastore_with_progress(datastore, db_path, progress_callback)
            return {
                'success': True,
                'type': 'local',
                'tables_count': result.get('tables_count', 0),
            }
            
    except Exception as exc:
        logger.exception(f"[CELERY] Re-indexing failed: {datastore_id}")
        
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
        }


# =============================================================================
# QUERY TASKS
# =============================================================================

@shared_task(
    bind=True,
    name='ingest.execute_large_query',
    queue='queries',
    max_retries=2,
    time_limit=600,  # 10 minutes
    soft_time_limit=550,
)
def execute_large_query_task(
    self,
    datastore_id: str,
    question: str,
    related_ids: Optional[list] = None,
) -> Dict[str, Any]:
    """
    Execute a potentially large/slow query in the background.
    
    Reports progress:
    - Preparing query context
    - Generating SQL with AI
    - Executing query
    - Formatting results
    """
    from .models import DataStore
    from .services.operations import ask_datastore
    
    logger.info(f"[CELERY] Executing background query: {datastore_id}")
    
    ensure_db_connection()
    
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        
        # Progress: Preparing
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 1,
                'total': 4,
                'percent': 25,
                'step': 'Preparing',
                'message': 'Building query context...',
                'datastore_id': str(datastore_id),
            }
        )
        
        # Progress: Generating SQL
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 2,
                'total': 4,
                'percent': 50,
                'step': 'Generating SQL',
                'message': 'AI is generating SQL query...',
                'datastore_id': str(datastore_id),
            }
        )
        
        result = ask_datastore(
            datastore,
            question,
            related_ids=related_ids or [],
        )
        
        # Progress: Complete
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 4,
                'total': 4,
                'percent': 100,
                'step': 'Complete',
                'message': 'Query executed successfully',
                'datastore_id': str(datastore_id),
            }
        )
        
        logger.info(f"[CELERY] ✅ Query completed: {datastore_id}")
        
        return {
            'success': True,
            'datastore_id': str(datastore_id),
            'question': question,
            'plan': result.get('plan', {}),
            'results': result.get('results', {}),
            'executed_at': datetime.now().isoformat(),
        }
        
    except DataStore.DoesNotExist:
        return {
            'success': False,
            'error': f'DataStore not found: {datastore_id}',
        }
        
    except Exception as exc:
        logger.exception(f"[CELERY] Query execution failed: {datastore_id}")
        
        return {
            'success': False,
            'error': str(exc),
            'datastore_id': str(datastore_id),
        }


# =============================================================================
# SCHEMA SCANNING TASKS WITH PROGRESS
# =============================================================================

@shared_task(
    bind=True,
    name='ingest.scan_online_schema',
    queue='indexing',
    max_retries=3,
    time_limit=900,  # 15 minutes
)
def scan_online_schema_task(self, datastore_id: str) -> Dict[str, Any]:
    """
    Scan and cache the full schema of an online database.
    
    Reports progress for each table scanned.
    """
    from .models import DataStore, TableProfile
    from .services.db_connection import (
        parse_connection_string,
        list_tables,
        get_table_schema,
        get_foreign_keys,
    )
    
    logger.info(f"[CELERY] Scanning online database schema: {datastore_id}")
    
    ensure_db_connection()
    
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        
        if not datastore.is_online_database:
            raise ValueError("Not an online database")
        
        # Progress: Connecting
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': 100,
                'percent': 0,
                'step': 'Connecting',
                'message': 'Connecting to database...',
                'datastore_id': str(datastore_id),
            }
        )
        
        config = parse_connection_string(datastore.connection_string)
        
        # Progress: Listing tables
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 5,
                'total': 100,
                'percent': 5,
                'step': 'Listing Tables',
                'message': 'Fetching table list...',
                'datastore_id': str(datastore_id),
            }
        )
        
        # Get all tables
        tables_data = list_tables(config, str(datastore_id))
        total_tables = len(tables_data)
        
        # Get foreign keys
        try:
            foreign_keys = get_foreign_keys(config, str(datastore_id))
        except Exception:
            foreign_keys = []
        
        # Create/update TableProfile records with progress
        for i, table_data in enumerate(tables_data):
            table_name = table_data.get('table_name')
            
            # Update progress
            progress_percent = 10 + int((i / total_tables) * 80)  # 10-90%
            self.update_state(
                state='PROGRESS',
                meta={
                    'current': i + 1,
                    'total': total_tables,
                    'percent': progress_percent,
                    'step': 'Scanning Tables',
                    'message': f'Scanning table: {table_name} ({i+1}/{total_tables})',
                    'datastore_id': str(datastore_id),
                    'details': {'current_table': table_name},
                }
            )
            
            try:
                columns = get_table_schema(config, table_name, str(datastore_id))
                
                TableProfile.objects.update_or_create(
                    datastore=datastore,
                    table_name=table_name,
                    defaults={
                        'row_count': table_data.get('row_count', 0),
                        'column_details': [
                            {'name': c.get('name'), 'type': c.get('type')}
                            for c in columns
                        ],
                    }
                )
            except Exception as e:
                logger.warning(f"Failed to scan table {table_name}: {e}")
        
        # Progress: Finalizing
        self.update_state(
            state='PROGRESS',
            meta={
                'current': total_tables,
                'total': total_tables,
                'percent': 95,
                'step': 'Finalizing',
                'message': 'Updating metadata...',
                'datastore_id': str(datastore_id),
            }
        )
        
        # Update datastore metadata
        datastore.metadata = datastore.metadata or {}
        datastore.metadata.update({
            'schema_loaded': True,
            'table_count': len(tables_data),
            'schema_scanned_at': datetime.now().isoformat(),
            'foreign_key_count': len(foreign_keys),
        })
        datastore.last_synced_at = timezone.now()
        datastore.save(update_fields=['metadata', 'last_synced_at'])
        
        logger.info(f"[CELERY] ✅ Schema scan complete: {len(tables_data)} tables")
        
        return {
            'success': True,
            'datastore_id': str(datastore_id),
            'tables_count': len(tables_data),
            'foreign_keys_count': len(foreign_keys),
        }
        
    except Exception as exc:
        logger.exception(f"[CELERY] Schema scan failed: {datastore_id}")
        
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
        }


# =============================================================================
# DATA PROFILING TASKS
# =============================================================================

@shared_task(
    bind=True,
    name='ingest.profile_table_data',
    queue='default',
    max_retries=2,
    time_limit=600,
)
def profile_table_data_task(
    self,
    datastore_id: str,
    table_name: str,
) -> Dict[str, Any]:
    """
    Generate a comprehensive data profile for a table.
    
    Reports progress through profiling stages.
    """
    from pathlib import Path
    import pandas as pd
    from .models import DataStore, TableProfile
    from .services.data_profiler import generate_profile, assess_quality
    from .services.sqlite_inspector import sqlite_connection
    
    logger.info(f"[CELERY] Profiling table: {table_name} in {datastore_id}")
    
    ensure_db_connection()
    
    try:
        datastore = DataStore.objects.get(id=datastore_id)
        table = TableProfile.objects.get(datastore=datastore, table_name=table_name)
        
        # Progress: Loading data
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 1,
                'total': 4,
                'percent': 25,
                'step': 'Loading Data',
                'message': f'Loading sample data from {table_name}...',
                'datastore_id': str(datastore_id),
            }
        )
        
        if datastore.is_online_database:
            from .services.db_connection import parse_connection_string, execute_query
            
            config = parse_connection_string(datastore.connection_string)
            result = execute_query(
                config,
                f"SELECT * FROM {table_name} LIMIT 10000",
                limit=10000,
                datastore_id=str(datastore_id)
            )
            
            df = pd.DataFrame(result.get('rows', []), columns=result.get('columns', []))
        else:
            db_path = Path(datastore.db_file.path)
            with sqlite_connection(db_path) as conn:
                df = pd.read_sql_query(f"SELECT * FROM '{table_name}' LIMIT 10000", conn)
        
        # Progress: Generating statistics
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 2,
                'total': 4,
                'percent': 50,
                'step': 'Analyzing',
                'message': 'Generating column statistics...',
                'datastore_id': str(datastore_id),
            }
        )
        
        stats = generate_profile(df)
        
        # Progress: Quality assessment
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 3,
                'total': 4,
                'percent': 75,
                'step': 'Quality Check',
                'message': 'Assessing data quality...',
                'datastore_id': str(datastore_id),
            }
        )
        
        quality = assess_quality(stats)
        
        # Progress: Saving
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 4,
                'total': 4,
                'percent': 100,
                'step': 'Complete',
                'message': 'Profile complete!',
                'datastore_id': str(datastore_id),
            }
        )
        
        # Update table profile
        table.quality_score = quality.get('score', 0)
        table.quality_report = {
            'stats': stats,
            'quality': quality,
            'profiled_at': datetime.now().isoformat(),
            'row_sample_size': len(df),
        }
        table.save(update_fields=['quality_score', 'quality_report'])
        
        logger.info(f"[CELERY] ✅ Profile complete: {table_name} (score: {quality.get('score', 0)})")
        
        return {
            'success': True,
            'table_name': table_name,
            'quality_score': quality.get('score', 0),
            'quality_summary': quality.get('summary', ''),
        }
        
    except Exception as exc:
        logger.exception(f"[CELERY] Profiling failed: {table_name}")
        
        return {
            'success': False,
            'error': str(exc),
        }


# =============================================================================
# MAINTENANCE TASKS
# =============================================================================

@shared_task(
    name='ingest.cleanup_stale_data',
    queue='default',
)
def cleanup_stale_data_task() -> Dict[str, Any]:
    """
    Periodic cleanup task to remove stale data.
    
    This should be scheduled to run daily using Celery Beat.
    """
    from .models import DataStore, OperationLog
    from datetime import timedelta
    
    logger.info("[CELERY] Running cleanup task")
    
    ensure_db_connection()
    
    try:
        # Clean up old operation logs (older than 30 days)
        cutoff = timezone.now() - timedelta(days=30)
        deleted_logs, _ = OperationLog.objects.filter(created_at__lt=cutoff).delete()
        
        # Clean up disconnected online datastores (optional)
        disconnected = DataStore.objects.filter(
            source_type='online',
            is_connected=False,
            updated_at__lt=cutoff,
        )
        
        logger.info(f"[CELERY] Cleaned up {deleted_logs} old operation logs")
        
        return {
            'success': True,
            'deleted_logs': deleted_logs,
        }
        
    except Exception as exc:
        logger.exception("[CELERY] Cleanup task failed")
        return {
            'success': False,
            'error': str(exc),
        }
