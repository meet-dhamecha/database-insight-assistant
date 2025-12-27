from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from django.conf import settings
from django.http import FileResponse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound, ValidationError

from .models import DataStore, TableProfile
from .serializers import (
    DataStoreSerializer,
    DataStoreConnectSerializer,
    QuerySerializer,
    UploadSerializer,
    TableProfileSerializer,
    OnlineQuerySerializer,
    PaginationSerializer,
)
from .services.operations import ask_datastore, ingest_sqlite
from .services.sqlite_inspector import count_rows, fetch_table_rows, sqlite_connection

# Import online database service
try:
    from .services.db_connection import (
        parse_connection_string,
        test_connection,
        get_connection,
        list_tables,
        get_table_schema,
        get_table_rows,
        execute_query,
        get_database_info,
        invalidate_cache,
        DatabaseConnectionError,
        UnsupportedDatabaseError,
    )
    DB_CONNECTION_AVAILABLE = True
except ImportError as e:
    DB_CONNECTION_AVAILABLE = False
    logging.warning(f"Database connection service not available: {e}")


logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """Health check endpoint for Docker and load balancers."""
    
    def get(self, request, *args, **kwargs):
        """Return health status of the application."""
        from django.db import connection
        
        health_status = {
            "status": "healthy",
            "services": {}
        }
        
        # Check database connectivity
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            health_status["services"]["database"] = "healthy"
        except Exception as e:
            health_status["services"]["database"] = f"unhealthy: {str(e)}"
            health_status["status"] = "unhealthy"
        
        # Check Redis connectivity
        try:
            from django.core.cache import cache
            cache.set('health_check', 'ok', timeout=10)
            if cache.get('health_check') == 'ok':
                health_status["services"]["cache"] = "healthy"
            else:
                health_status["services"]["cache"] = "degraded"
        except Exception as e:
            health_status["services"]["cache"] = f"unavailable: {str(e)}"
        
        # Check Celery worker connectivity
        try:
            from localdbai.celery import app as celery_app
            
            # Ping the message broker
            inspector = celery_app.control.inspect()
            active_workers = inspector.active()
            
            if active_workers:
                worker_count = len(active_workers)
                active_tasks = sum(len(tasks) for tasks in active_workers.values())
                health_status["services"]["celery"] = f"healthy ({worker_count} workers, {active_tasks} active tasks)"
            else:
                health_status["services"]["celery"] = "no workers available"
        except ImportError:
            health_status["services"]["celery"] = "not configured"
        except Exception as e:
            health_status["services"]["celery"] = f"unavailable: {str(e)}"
        
        status_code = status.HTTP_200_OK if health_status["status"] == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(health_status, status=status_code)


class DataStoreListView(generics.ListAPIView):
    queryset = DataStore.objects.prefetch_related("tables").all()
    serializer_class = DataStoreSerializer
    
    def list(self, request, *args, **kwargs):
        # Filter by source type if requested
        source_type = request.query_params.get("source_type")
        if source_type:
            self.queryset = self.queryset.filter(source_type=source_type)
        
        # Refresh row counts if requested (only for local files)
        refresh = request.query_params.get("refresh", "false").lower() == "true"
        if refresh:
            datastores = self.get_queryset()
            for datastore in datastores:
                if datastore.is_local_file and datastore.db_file:
                    try:
                        db_path = Path(datastore.db_file.path)
                        with sqlite_connection(db_path) as conn:
                            for table in datastore.tables.all():
                                try:
                                    actual_count = count_rows(conn, table.table_name)
                                    if actual_count != table.row_count:
                                        table.row_count = actual_count
                                        table.save(update_fields=["row_count"])
                                except Exception as e:
                                    logger.warning(f"Failed to update row count for {table.table_name}: {e}")
                    except Exception as e:
                        logger.warning(f"Failed to refresh datastore {datastore.id}: {e}")
        
        return super().list(request, *args, **kwargs)


class DataStoreDetailView(generics.RetrieveAPIView):
    queryset = DataStore.objects.prefetch_related("tables").all()
    serializer_class = DataStoreSerializer
    lookup_field = "id"

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context


class DataStoreDeleteView(APIView):
    """
    Delete a datastore and all associated resources.
    
    The pre_delete signal (in signals.py) automatically handles:
    - Physical database file deletion
    - ChromaDB embedding collection cleanup
    - Orphaned operation log removal
    """
    def delete(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        # Log the deletion request
        datastore_name = datastore.name
        datastore_id = str(datastore.id)
        is_online = datastore.is_online_database
        
        logger.info(f"Delete request received for DataStore: {datastore_name} (ID: {datastore_id})")
        
        try:
            # Invalidate cache for online databases
            if is_online and DB_CONNECTION_AVAILABLE:
                invalidate_cache(datastore_id)
            
            datastore.delete()
            
            logger.info(f"Successfully deleted DataStore: {datastore_name} (ID: {datastore_id})")
            return Response(
                {
                    "message": f"DataStore '{datastore_name}' and all associated resources have been deleted.",
                    "deleted_id": datastore_id
                },
                status=status.HTTP_200_OK
            )
        except Exception as exc:
            logger.exception(f"Failed to delete DataStore: {datastore_name} (ID: {datastore_id})")
            return Response(
                {
                    "error": "Failed to delete datastore",
                    "detail": str(exc)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreUploadView(APIView):
    """
    Upload database files (SQLite, CSV, JSON, XML, SQL).
    
    Files are saved instantly and indexing runs in the background via Celery.
    Response includes task_id(s) for polling indexing status.
    """
    parser_classes = [MultiPartParser]

    def post(self, request, *args, **kwargs):
        files = request.FILES.getlist("files")
        if not files:
            files = request.FILES.getlist("files[]")
        if not files and request.FILES.get("files"):
            files = [request.FILES.get("files")]

        serializer = UploadSerializer(data={"files": files})
        serializer.is_valid(raise_exception=True)
        datastores = []
        errors = []
        indexing_tasks = []
        
        # Check if Celery is available
        celery_available = True
        try:
            from .tasks import index_datastore_task
        except ImportError:
            celery_available = False
            logger.warning("Celery not available, using synchronous indexing")
        
        for file_obj in serializer.validated_data["files"]:
            try:
                if celery_available:
                    # Fast path: Save file instantly, index in background
                    datastore = ingest_sqlite(file_obj, async_index=True)
                    
                    # Queue indexing task
                    result = index_datastore_task.delay(str(datastore.id))
                    
                    indexing_tasks.append({
                        "datastore_id": str(datastore.id),
                        "task_id": result.id,
                        "status_url": f"/api/tasks/{result.id}/status/",
                    })
                    
                    logger.info(f"Queued async indexing for {datastore.name}, task_id: {result.id}")
                else:
                    # Fallback: Synchronous indexing (original behavior)
                    datastore = ingest_sqlite(file_obj, async_index=False)
                
                datastores.append(
                    DataStoreSerializer(datastore, context={"request": request}).data
                )
            except Exception as exc:  # pylint: disable=broad-except
                logger.exception("Failed to ingest file %s", getattr(file_obj, "name", "<unknown>"))
                errors.append(
                    {
                        "filename": getattr(file_obj, "name", "unknown"),
                        "error": str(exc),
                    }
                )

        http_status = status.HTTP_201_CREATED if datastores else status.HTTP_400_BAD_REQUEST
        
        response_data = {
            "datastores": datastores, 
            "errors": errors,
        }
        
        if indexing_tasks:
            response_data["indexing_tasks"] = indexing_tasks
            response_data["message"] = f"Uploaded {len(datastores)} file(s). Indexing in background..."
            response_data["indexing_note"] = "Files are being indexed asynchronously. Query features will be available shortly."
        
        return Response(response_data, status=http_status)


class DataStoreConnectView(APIView):
    """
    Connect to an online database using a connection string.
    
    Supports: PostgreSQL, MySQL, Microsoft SQL Server
    
    OPTIMIZED: Connection is now instant! Schema is fetched lazily when needed.
    """
    
    def post(self, request, *args, **kwargs):
        import time
        from django.db import transaction
        
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database connections are not available. Install required drivers."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        serializer = DataStoreConnectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        connection_string = data['connection_string']
        name = data['name']
        
        try:
            # Parse connection string
            config = parse_connection_string(connection_string)
            db_type = data.get('db_type') or config['db_type']
            
            # Test the connection (fast - just one query)
            success, message = test_connection(connection_string)
            if not success:
                return Response(
                    {"error": f"Connection failed: {message}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # =====================================================================
            # FAST PATH: Just count tables, don't fetch schemas yet!
            # This makes connection instant like MySQL Workbench
            # =====================================================================
            
            # Quick table count (single query - no row counts yet)
            with get_connection(config) as conn:
                if db_type == 'postgresql':
                    with conn.cursor() as cursor:
                        cursor.execute("""
                            SELECT table_name 
                            FROM information_schema.tables 
                            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                        """)
                        table_names = [row[0] for row in cursor.fetchall()]
                elif db_type == 'mysql':
                    with conn.cursor() as cursor:
                        cursor.execute("""
                            SELECT TABLE_NAME 
                            FROM information_schema.tables 
                            WHERE table_schema = DATABASE()
                        """)
                        raw_rows = cursor.fetchall()
                        # MySQL DictCursor returns dict with uppercase keys
                        table_names = []
                        for row in raw_rows:
                            if isinstance(row, dict):
                                # Try uppercase first (standard), then lowercase
                                name = row.get('TABLE_NAME') or row.get('table_name')
                            else:
                                name = row[0]
                            if name:
                                table_names.append(name)
                elif db_type == 'mssql':
                    cursor = conn.cursor()
                    cursor.execute("SELECT name FROM sys.tables")
                    table_names = [row[0] for row in cursor.fetchall()]
                    cursor.close()
                else:
                    table_names = []
            
            tables_count = len(table_names)
            logger.info(f"Quick connect: found {tables_count} tables in {db_type} database")
            
            # =====================================================================
            # Create datastore WITHOUT detailed table profiles (instant!)
            # Table profiles will be created lazily when user views them
            # =====================================================================
            max_retries = 3
            retry_delay = 1
            
            for attempt in range(max_retries):
                try:
                    with transaction.atomic():
                        # Create the datastore (minimal metadata)
                        datastore = DataStore.objects.create(
                            name=name,
                            source_type=DataStore.SOURCE_ONLINE,
                            db_type=db_type,
                            connection_string=connection_string,
                            host=config.get('host', ''),
                            port=config.get('port'),
                            database_name=config.get('database', ''),
                            username=config.get('username', ''),
                            is_connected=True,
                            last_synced_at=timezone.now(),
                            notes=data.get('notes', ''),
                            embedding_collection=f"online_{uuid.uuid4().hex[:12]}",
                            metadata={
                                'table_count': tables_count,
                                'table_names': table_names[:100],  # Store first 100 names for quick access
                                'schema_loaded': False,  # Mark that detailed schema not loaded yet
                            }
                        )
                        
                        # DON'T create TableProfile entries now - too slow!
                        # They will be created on-demand when user views a table
                    
                    logger.info(f"✅ INSTANT connect to {name} ({db_type}): {tables_count} tables")
                    break
                    
                except Exception as db_error:
                    error_str = str(db_error).lower()
                    if ("database is locked" in error_str or "operational" in error_str) and attempt < max_retries - 1:
                        logger.warning(f"Database locked, retrying (attempt {attempt + 1}/{max_retries})...")
                        from django.db import connections
                        connections.close_all()
                        time.sleep(retry_delay * (attempt + 1))
                        continue
                    else:
                        raise
            
            # =================================================================
            # AUTO-INDEX SCHEMA IN QDRANT (runs in BACKGROUND via Celery!)
            # =================================================================
            # For large databases (50+ tables), indexing can take 30-60 seconds
            # We use Celery for reliable background processing with task tracking
            
            indexing_task_id = None
            indexing_method = "none"
            
            try:
                # Try Celery first (preferred for production)
                from .tasks import index_online_datastore_task
                
                result = index_online_datastore_task.delay(str(datastore.id))
                indexing_task_id = result.id
                indexing_method = "celery"
                
                logger.info(f"🚀 Started Celery background indexing for {tables_count} tables, task_id: {result.id}")
                
            except ImportError:
                # Celery not available, fall back to threading
                import threading
                
                def _background_index():
                    """Run indexing in background thread."""
                    try:
                        from .services.operations import index_online_datastore
                        result = index_online_datastore(datastore)
                        if result.get('success'):
                            logger.info(f"✅ Background indexed {result.get('indexed_tables')} tables for {datastore.name}")
                        else:
                            logger.warning(f"Background indexing partial: {result.get('error')}")
                    except Exception as e:
                        logger.warning(f"Background indexing failed: {e}")
                
                index_thread = threading.Thread(target=_background_index, daemon=True)
                index_thread.start()
                indexing_method = "threading"
                
                logger.info(f"🚀 Started thread background indexing for {tables_count} tables (Celery unavailable)")
            
            response_data = {
                "datastore": DataStoreSerializer(datastore, context={"request": request}).data,
                "message": f"✅ Connected instantly to {db_type} database! Schema indexing in background...",
                "tables_count": tables_count,
                "indexing_status": "in_progress",
                "indexing_method": indexing_method,
                "indexing_note": "Schema is being indexed in background. Semantic search will be available in ~30 seconds.",
            }
            
            if indexing_task_id:
                response_data["indexing_task_id"] = indexing_task_id
                response_data["status_url"] = f"/api/tasks/{indexing_task_id}/status/"
            
            return Response(response_data, status=status.HTTP_201_CREATED)
            
        except UnsupportedDatabaseError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.exception("Failed to connect to database")
            return Response(
                {"error": f"Connection failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )



class DataStoreTestConnectionView(APIView):
    """Test a database connection string without saving."""
    
    def post(self, request, *args, **kwargs):
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database connections are not available."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        connection_string = request.data.get('connection_string', '')
        if not connection_string:
            return Response(
                {"error": "Connection string is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            config = parse_connection_string(connection_string)
            success, message = test_connection(connection_string)
            
            if success:
                # Get additional info
                tables = list_tables(config)
                db_info = get_database_info(config)
                
                return Response({
                    "success": True,
                    "message": message,
                    "db_type": config['db_type'],
                    "host": config.get('host'),
                    "database": config.get('database'),
                    "tables_count": len(tables),
                    "version": db_info.get('version', 'Unknown'),
                })
            else:
                return Response({
                    "success": False,
                    "message": message,
                })
                
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e),
            })


class DataStoreRefreshView(APIView):
    """Refresh metadata for an online database connection."""
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "This endpoint is only for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database connections are not available."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        try:
            config = parse_connection_string(datastore.connection_string)
            
            # Invalidate cache
            invalidate_cache(str(datastore.id))
            
            # Refresh table list
            tables_data = list_tables(config, str(datastore.id))
            
            # Update existing tables and create new ones
            existing_tables = {t.table_name: t for t in datastore.tables.all()}
            
            for table_data in tables_data:
                table_name = table_data['table_name']
                
                if table_name in existing_tables:
                    table = existing_tables[table_name]
                    table.row_count = table_data.get('row_count', 0)
                    table.save(update_fields=['row_count', 'updated_at'])
                else:
                    # New table - Create profile WITHOUT fetching detailed schema (Too slow!)
                    # Schema will be fetched lazily when user views the table
                    TableProfile.objects.create(
                        datastore=datastore,
                        table_name=table_name,
                        row_count=table_data.get('row_count', 0),
                        column_details=[],  # Empty list, will be populated on-demand
                    )
            
            # Update metadata
            datastore.is_connected = True
            datastore.last_synced_at = timezone.now()
            datastore.last_connection_error = ''
            datastore.metadata.update({
                'table_count': len(tables_data),
                'total_rows': sum(t.get('row_count', 0) for t in tables_data),
            })
            datastore.save()
            
            return Response({
                "message": "Metadata refreshed successfully",
                "tables_count": len(tables_data),
            })
            
        except Exception as e:
            datastore.is_connected = False
            datastore.last_connection_error = str(e)
            datastore.save()
            return Response(
                {"error": f"Refresh failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreIndexView(APIView):
    """
    Index online database schema into Qdrant for semantic search.
    
    This creates embeddings for:
    - Table names and column definitions
    - Foreign key relationships
    - Sample data (limited rows)
    
    This enables the AI to use semantic search for online databases,
    similar to how local SQLite files are indexed.
    """
    
    def post(self, request, *args, **kwargs):
        from .services.operations import index_online_datastore
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "This endpoint is only for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database connections are not available."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        try:
            result = index_online_datastore(datastore)
            
            if result.get('success'):
                return Response({
                    "message": result.get('message'),
                    "indexed_tables": result.get('indexed_tables'),
                    "total_tables": result.get('total_tables'),
                    "skipped": result.get('skipped', 0),
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "error": result.get('error', 'Unknown error'),
                    "indexed_tables": result.get('indexed_tables', 0),
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except Exception as e:
            logger.exception("Failed to index online database")
            return Response(
                {"error": f"Indexing failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreQueryView(APIView):
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        serializer = QuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        try:
            result = ask_datastore(
                datastore,
                payload["question"],
                related_ids=payload.get("related_datastores", []),
            )
        except Exception as exc:  # pylint: disable=broad-except
            logger.exception("Query execution failed")
            return Response(
                {"detail": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        return Response(result, status=status.HTTP_200_OK)


class DataStoreTableListView(APIView):
    """List all tables in a datastore with optional refresh."""
    
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        # Handle online databases differently
        if datastore.is_online_database:
            return self._handle_online_database(request, datastore)
        
        return self._handle_local_file(request, datastore)
    
    def _handle_local_file(self, request, datastore):
        """Handle table listing for local SQLite files."""
        tables = datastore.tables.all()
        
        # Get fresh row counts from the actual database
        refresh = request.query_params.get("refresh", "false").lower() == "true"
        if refresh and datastore.db_file:
            db_path = Path(datastore.db_file.path)
            with sqlite_connection(db_path) as conn:
                for table in tables:
                    try:
                        actual_count = count_rows(conn, table.table_name)
                        if actual_count != table.row_count:
                            table.row_count = actual_count
                            table.save(update_fields=["row_count"])
                    except Exception as e:
                        logger.warning(f"Failed to update row count for {table.table_name}: {e}")
        
        serializer = TableProfileSerializer(tables, many=True)
        return Response({
            "source": "local",
            "tables": serializer.data,
        }, status=status.HTTP_200_OK)
    
    def _handle_online_database(self, request, datastore):
        """Handle table listing for online databases."""
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database support not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        refresh = request.query_params.get("refresh", "false").lower() == "true"
        
        try:
            config = parse_connection_string(datastore.connection_string)
            
            if refresh:
                invalidate_cache(str(datastore.id))
            
            # Get tables from database (with caching)
            tables_data = list_tables(config, str(datastore.id))
            
            return Response({
                "source": "online",
                "db_type": datastore.db_type,
                "tables": tables_data,
                "is_connected": True,
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception(f"Failed to list tables for online database: {datastore.id}")
            return Response({
                "source": "online",
                "error": str(e),
                "is_connected": False,
                # Fall back to cached metadata
                "tables": TableProfileSerializer(datastore.tables.all(), many=True).data,
            }, status=status.HTTP_200_OK)


class DataStoreTableRowsView(APIView):
    """Get paginated rows from a table."""
    
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        table_name = kwargs["table_name"]
        
        # Parse pagination parameters
        limit = self._parse_int_param(request.query_params.get("limit"), default=250)
        offset = self._parse_int_param(request.query_params.get("offset"), default=0)
        order_by = request.query_params.get("order_by")
        
        # Cap limit at 1000 for performance
        if limit is not None:
            limit = min(limit, 1000)
        
        if datastore.is_online_database:
            return self._handle_online_database(datastore, table_name, limit, offset, order_by)
        
        return self._handle_local_file(datastore, table_name, limit, offset, order_by)
    
    def _handle_local_file(self, datastore, table_name, limit, offset, order_by):
        """Handle row fetching for local SQLite files."""
        try:
            profile = datastore.tables.get(table_name=table_name)
        except datastore.tables.model.DoesNotExist as exc:
            raise NotFound("Table not found") from exc

        if order_by:
            valid_columns = {
                column.get("name")
                for column in (profile.column_details or [])
                if column.get("name")
            }
            if order_by not in valid_columns:
                raise ValidationError({"order_by": "Invalid column specified"})
            order_by = f'"{order_by}"'

        db_path = Path(datastore.db_file.path)
        with sqlite_connection(db_path) as conn:
            rows = fetch_table_rows(
                conn,
                table_name,
                limit=limit,
                offset=offset or 0,
                order_by=order_by,
            )

        total_count = profile.row_count
        has_more = (offset + len(rows)) < total_count if limit else False
        
        return Response({
            "source": "local",
            "table": table_name,
            "rows": rows,
            "columns": [c.get('name') for c in (profile.column_details or [])],
            "returned_count": len(rows),
            "total_count": total_count,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "has_more": has_more,
                "page": offset // limit + 1 if limit else 1,
                "total_pages": (total_count + limit - 1) // limit if limit else 1,
            }
        }, status=status.HTTP_200_OK)
    
    def _handle_online_database(self, datastore, table_name, limit, offset, order_by):
        """Handle row fetching for online databases with Redis caching."""
        import hashlib
        from django.core.cache import cache
        
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database support not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        # =======================================================================
        # CHECK REDIS CACHE FOR TABLE ROWS
        # =======================================================================
        def _get_rows_cache_key():
            """Generate unique cache key for table rows with pagination."""
            key_parts = f"{datastore.id}:{table_name}:{limit}:{offset}:{order_by}"
            hash_val = hashlib.md5(key_parts.encode()).hexdigest()[:12]
            return f"table_rows:{hash_val}"
        
        cache_key = _get_rows_cache_key()
        cached_result = cache.get(cache_key)
        
        if cached_result:
            logger.info(f"✓ Cache HIT for table rows: {table_name} (offset={offset})")
            return Response({
                **cached_result,
                "from_cache": True,
            }, status=status.HTTP_200_OK)
        
        logger.info(f"✗ Cache MISS for table rows: {table_name} (offset={offset})")
        
        try:
            config = parse_connection_string(datastore.connection_string)
            
            result = get_table_rows(
                config,
                table_name,
                limit=limit or 250,
                offset=offset or 0,
                order_by=order_by,
                datastore_id=str(datastore.id)
            )
            
            response_data = {
                "source": "online",
                "db_type": datastore.db_type,
                "table": table_name,
                "rows": result['rows'],
                "columns": result['columns'],
                "returned_count": len(result['rows']),
                "total_count": result['total_count'],
                "pagination": result['pagination'],
            }
            
            # Cache for 5 minutes (300 seconds)
            # Shorter TTL than query cache since table data changes more often
            cache.set(cache_key, response_data, timeout=300)
            logger.info(f"✓ Cached table rows: {table_name} (offset={offset})")
            
            return Response({
                **response_data,
                "from_cache": False,
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception(f"Failed to fetch rows from online database")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


    @staticmethod
    def _parse_int_param(value: Optional[str], default: Optional[int] = None) -> Optional[int]:
        if value is None or value == "":
            return default
        if isinstance(value, str) and value.lower() == "all":
            return None
        try:
            parsed = int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Invalid numeric parameter") from exc
        if parsed < 0:
            return default
        return parsed


class DataStoreTableSchemaView(APIView):
    """Get column schema for a table."""
    
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        table_name = kwargs["table_name"]
        
        if datastore.is_online_database:
            if not DB_CONNECTION_AVAILABLE:
                return Response(
                    {"error": "Online database support not available"},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE
                )
            
            try:
                config = parse_connection_string(datastore.connection_string)
                columns = get_table_schema(config, table_name, str(datastore.id))
                return Response({
                    "source": "online",
                    "table": table_name,
                    "columns": columns,
                })
            except Exception as e:
                return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        # Local file
        try:
            profile = datastore.tables.get(table_name=table_name)
            return Response({
                "source": "local",
                "table": table_name,
                "columns": profile.column_details,
                "schema_sql": profile.schema_sql,
            })
        except datastore.tables.model.DoesNotExist:
            raise NotFound("Table not found")


class DataStoreExecuteQueryView(APIView):
    """
    Execute a SQL query DIRECTLY on an online database.
    This bypasses AI and executes instantly - like MySQL Workbench.
    
    Cached for 5 minutes for repeat query performance.
    """
    
    def post(self, request, *args, **kwargs):
        import time
        import hashlib
        from django.core.cache import cache
        
        start_time = time.time()
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        # For online DBs, check connection availability
        if datastore.is_online_database and not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database support not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
        serializer = OnlineQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        sql = serializer.validated_data['sql']
        limit = serializer.validated_data.get('limit', 1000)
        
        # Security: Only allow SELECT queries
        sql_upper = sql.strip().upper()
        if not sql_upper.startswith('SELECT'):
            return Response(
                {"error": "Only SELECT queries are allowed. Use the AI query endpoint for other operations."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # =======================================================================
        # CHECK CACHE FOR INSTANT RESPONSE
        # =======================================================================
        cache_key = f"direct_sql:{datastore.id}:{hashlib.md5(sql.encode()).hexdigest()[:12]}"
        cached_result = cache.get(cache_key)
        
        if cached_result:
            execution_time = time.time() - start_time
            logger.info(f"✓ Direct SQL cache HIT: {sql[:50]}... ({execution_time:.3f}s)")
            return Response({
                **cached_result,
                "from_cache": True,
                "execution_time_ms": round(execution_time * 1000, 2),
            })
        
        try:
            query_start = time.time()
            
            if datastore.is_online_database:
                # Online Database Execution
                config = parse_connection_string(datastore.connection_string)
                result = execute_query(config, sql, limit, str(datastore.id))
            else:
                # Local SQLite Execution
                if not datastore.db_file:
                     return Response(
                        {"error": "No database file associated with this datastore"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                db_path = Path(datastore.db_file.path)
                with sqlite_connection(db_path) as conn:
                    cursor = conn.cursor()
                    cursor.execute(sql)
                    
                    # Get columns
                    columns = [description[0] for description in cursor.description] if cursor.description else []
                    
                    # Fetch rows
                    if limit:
                        db_rows = cursor.fetchmany(limit)
                    else:
                        db_rows = cursor.fetchall()
                    
                    # Convert sqlite3.Row objects to dicts for serialization/pickling
                    rows = [dict(row) for row in db_rows]
                        
                    result = {
                        'rows': rows,
                        'columns': columns,
                        'row_count': len(rows)
                    }
            
            query_time = time.time() - query_start
            
            response_data = {
                "source": "online_direct" if datastore.is_online_database else "local_direct",
                "db_type": datastore.db_type or "sqlite",
                "sql": sql,
                "rows": result['rows'],
                "columns": result['columns'],
                "row_count": result['row_count'],
                "query_time_ms": round(query_time * 1000, 2),
            }
            
            # Cache for 5 minutes
            cache.set(cache_key, response_data, timeout=300)
            
            execution_time = time.time() - start_time
            logger.info(f"✓ Direct SQL executed: {sql[:50]}... ({query_time:.3f}s query, {execution_time:.3f}s total)")
            
            return Response({
                **response_data,
                "from_cache": False,
                "execution_time_ms": round(execution_time * 1000, 2),
            })
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.exception("Query execution failed")
            return Response(
                {"error": str(e), "execution_time_ms": round(execution_time * 1000, 2)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )



class DataStoreDownloadView(APIView):
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if datastore.is_online_database:
            return Response(
                {"error": "Online databases cannot be downloaded"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            file_path = datastore.db_file.path
            filename = datastore.original_filename
            
            response = FileResponse(
                open(file_path, 'rb'),
                content_type='application/octet-stream'
            )
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except Exception as exc:
            logger.exception("Download failed")
            raise NotFound("File not found") from exc


# ============================================================================
# FAST CACHE MANAGEMENT ENDPOINTS
# ============================================================================

class DataStoreCacheStatusView(APIView):
    """Get cache status for an online database datastore."""
    
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "Cache status is only available for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from .services.online_db_cache import get_cache_status
            
            cache_status = get_cache_status(str(datastore.id))
            cache_status['datastore_name'] = datastore.name
            cache_status['db_type'] = datastore.db_type
            
            return Response(cache_status, status=status.HTTP_200_OK)
            
        except ImportError:
            return Response(
                {"error": "Fast cache module not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        except Exception as e:
            logger.exception("Failed to get cache status")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreCreateMirrorView(APIView):
    """Create or refresh SQLite mirror for fast access to online databases."""
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "Mirrors can only be created for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get options from request
        force_refresh = request.data.get('force_refresh', False)
        row_limit = request.data.get('row_limit', 50000)
        tables = request.data.get('tables', None)  # List of specific tables to mirror
        
        try:
            from .services.online_db_cache import (
                create_sqlite_mirror,
                export_datastore_to_json,
                get_cache_status,
            )
            
            # Create JSON export for fast AI context
            logger.info(f"Creating JSON export for datastore {datastore.id}")
            json_export = export_datastore_to_json(datastore, force_refresh=force_refresh)
            
            # Create SQLite mirror for fast queries
            logger.info(f"Creating SQLite mirror for datastore {datastore.id}")
            mirror_path = create_sqlite_mirror(
                datastore,
                tables=tables,
                row_limit=row_limit,
                force_refresh=force_refresh
            )
            
            # Get updated cache status
            cache_status = get_cache_status(str(datastore.id))
            
            return Response({
                "message": "Cache created successfully",
                "json_export": {
                    "tables_count": len(json_export.get('tables', [])),
                    "exported_at": json_export.get('exported_at'),
                },
                "sqlite_mirror": {
                    "path": str(mirror_path),
                    "tables_mirrored": cache_status.get('sqlite_mirror', {}).get('tables_mirrored', 0),
                    "total_rows": cache_status.get('sqlite_mirror', {}).get('total_rows', 0),
                    "size_mb": cache_status.get('sqlite_mirror', {}).get('file_size_mb', 0),
                },
                "cache_status": cache_status,
            }, status=status.HTTP_201_CREATED)
            
        except ImportError:
            return Response(
                {"error": "Fast cache module not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        except Exception as e:
            logger.exception("Failed to create cache/mirror")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreInvalidateCacheView(APIView):
    """Invalidate all caches for an online database."""
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "Cache invalidation is only for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from .services.online_db_cache import invalidate_datastore_cache
            
            invalidate_datastore_cache(str(datastore.id))
            
            # Also invalidate Redis cache from db_connection module
            if DB_CONNECTION_AVAILABLE:
                invalidate_cache(str(datastore.id))
            
            return Response({
                "message": "All caches invalidated successfully",
                "datastore_id": str(datastore.id),
            }, status=status.HTTP_200_OK)
            
        except ImportError:
            # Fall back to just Redis invalidation
            if DB_CONNECTION_AVAILABLE:
                invalidate_cache(str(datastore.id))
            return Response({
                "message": "Redis cache invalidated (fast cache module not available)",
                "datastore_id": str(datastore.id),
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.exception("Failed to invalidate cache")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreExportJSONView(APIView):
    """Export datastore metadata to JSON for fast access."""
    
    def get(self, request, *args, **kwargs):
        """Get the current JSON export for a datastore."""
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "JSON export is only for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from .services.online_db_cache import export_datastore_to_json
            
            force_refresh = request.query_params.get('refresh', 'false').lower() == 'true'
            json_export = export_datastore_to_json(datastore, force_refresh=force_refresh)
            
            return Response(json_export, status=status.HTTP_200_OK)
            
        except ImportError:
            return Response(
                {"error": "Fast cache module not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        except Exception as e:
            logger.exception("Failed to export JSON")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreFastQueryView(APIView):
    """Execute a fast query using SQLite mirror if available."""
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "Fast query is for online databases. Use regular query for local files."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        sql = request.data.get('sql', '')
        if not sql:
            return Response(
                {"error": "SQL query is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Security: Only allow SELECT queries
        sql_upper = sql.strip().upper()
        if not sql_upper.startswith('SELECT'):
            return Response(
                {"error": "Only SELECT queries are allowed for fast query"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        limit = request.data.get('limit', 1000)
        
        try:
            from .services.online_db_cache import execute_fast_query
            
            result = execute_fast_query(datastore, sql, limit=limit)
            
            return Response({
                "source": result.get('source', 'unknown'),
                "query_time_ms": result.get('query_time_ms'),
                "rows": result.get('rows', []),
                "columns": result.get('columns', []),
                "row_count": result.get('row_count', 0),
            }, status=status.HTTP_200_OK)
            
        except ImportError:
            # Fall back to regular online query
            if DB_CONNECTION_AVAILABLE:
                config = parse_connection_string(datastore.connection_string)
                result = execute_query(config, sql, limit, str(datastore.id))
                result['source'] = 'online_fallback'
                return Response(result, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "No query method available"},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE
                )
        except Exception as e:
            logger.exception("Fast query failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# ============================================================================
# LLAMAINDEX INTEGRATION ENDPOINTS
# ============================================================================
# These endpoints provide LlamaIndex-powered AI capabilities:
# - Text-to-SQL: Natural language to SQL query conversion
# - Schema Search: Semantic search over database schemas
# - Agent Query: Complex multi-step query handling
# - Hybrid Query: Combined document + SQL querying
# ============================================================================

# Import LlamaIndex service (graceful degradation if not available)
try:
    from .services.llamaindex_service import (
        llamaindex_service,
        query_with_llamaindex,
        search_database_schema,
        get_llamaindex_status,
        LlamaIndexQueryResult,
        SchemaSearchResult,
    )
    LLAMAINDEX_AVAILABLE = True
except ImportError as e:
    LLAMAINDEX_AVAILABLE = False
    logger.warning(f"LlamaIndex service not available: {e}")


class LlamaIndexStatusView(APIView):
    """
    Get the status of the LlamaIndex integration.
    
    Returns availability of all LlamaIndex components and current configuration.
    """
    
    def get(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "available": False,
                "message": "LlamaIndex is not installed. Run: pip install llama-index llama-index-llms-gemini llama-index-embeddings-huggingface",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        status_info = get_llamaindex_status()
        status_info['available'] = True
        status_info['enabled'] = getattr(settings, 'LLAMAINDEX_ENABLED', True)
        
        return Response(status_info, status=status.HTTP_200_OK)


class LlamaIndexQueryView(APIView):
    """
    Execute a natural language query using LlamaIndex.
    
    Supports multiple query types:
    - auto: Automatically select the best query approach
    - text_to_sql: Direct Text-to-SQL conversion
    - agent: Complex multi-step reasoning
    - hybrid: Combined schema understanding + SQL
    - schema_search: Semantic search over database schema
    
    POST body:
    {
        "question": "What are the top 10 customers by order total?",
        "query_type": "auto",  // optional, defaults to "auto"
        "use_cache": true      // optional, defaults to true
    }
    """
    
    def post(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
                "message": "Please install LlamaIndex packages: pip install llama-index llama-index-llms-gemini",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        # Validate request
        question = request.data.get('question', '')
        if not question:
            return Response(
                {"error": "Question is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        query_type = request.data.get('query_type', 'auto')
        use_cache = request.data.get('use_cache', True)
        
        valid_types = ['auto', 'text_to_sql', 'agent', 'hybrid', 'schema_search']
        if query_type not in valid_types:
            return Response(
                {"error": f"Invalid query_type. Must be one of: {valid_types}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            result = llamaindex_service.query(
                datastore,
                question,
                query_type=query_type,
                use_cache=use_cache
            )
            
            response_data = {
                "success": result.success,
                "query_type": result.query_type,
                "answer": result.answer,
                "sql_query": result.sql_query,
                "sql_result": result.sql_result,
                "source_nodes": result.source_nodes,
                "metadata": result.metadata,
                "execution_time_ms": result.execution_time_ms,
                "from_cache": result.from_cache,
            }
            
            if result.error:
                response_data["error"] = result.error
            
            return Response(
                response_data,
                status=status.HTTP_200_OK if result.success else status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            
        except Exception as e:
            logger.exception("LlamaIndex query failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LlamaIndexTextToSQLView(APIView):
    """
    Execute a Text-to-SQL query specifically.
    
    This endpoint uses LlamaIndex's NLSQLTableQueryEngine for optimized
    natural language to SQL conversion.
    
    POST body:
    {
        "question": "Show me all orders from last month",
        "use_cache": true
    }
    """
    
    def post(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        question = request.data.get('question', '')
        if not question:
            return Response(
                {"error": "Question is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        use_cache = request.data.get('use_cache', True)
        
        try:
            result = llamaindex_service.query_text_to_sql(
                datastore,
                question,
                use_cache=use_cache
            )
            
            return Response({
                "success": result.success,
                "answer": result.answer,
                "sql_query": result.sql_query,
                "execution_time_ms": result.execution_time_ms,
                "from_cache": result.from_cache,
                "error": result.error,
            }, status=status.HTTP_200_OK if result.success else status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except Exception as e:
            logger.exception("Text-to-SQL query failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LlamaIndexSchemaSearchView(APIView):
    """
    Semantic search over database schema.
    
    Find relevant tables and columns based on natural language queries.
    
    GET params:
    - query: Search query (e.g., "customer orders", "product prices")
    - top_k: Number of results to return (default: 5)
    """
    
    def get(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        query = request.query_params.get('query', '')
        if not query:
            return Response(
                {"error": "Query parameter is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            top_k = int(request.query_params.get('top_k', 5))
        except ValueError:
            top_k = 5
        
        try:
            results = llamaindex_service.search_schema(datastore, query, top_k=top_k)
            
            return Response({
                "success": True,
                "query": query,
                "results": [
                    {
                        "table_name": r.table_name,
                        "column_name": r.column_name,
                        "description": r.description,
                        "relevance_score": r.relevance_score,
                        "metadata": r.metadata,
                    }
                    for r in results
                ],
                "count": len(results),
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Schema search failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LlamaIndexAgentQueryView(APIView):
    """
    Execute a complex query using the SQL Agent.
    
    The agent can break down complex questions into multiple SQL operations
    and reason about the results.
    
    POST body:
    {
        "question": "Analyze sales trends and identify the top performing categories"
    }
    """
    
    def post(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        question = request.data.get('question', '')
        if not question:
            return Response(
                {"error": "Question is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            result = llamaindex_service.agent_query(datastore, question)
            
            return Response({
                "success": result.success,
                "answer": result.answer,
                "sql_query": result.sql_query,
                "metadata": result.metadata,
                "execution_time_ms": result.execution_time_ms,
                "error": result.error,
            }, status=status.HTTP_200_OK if result.success else status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except Exception as e:
            logger.exception("Agent query failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LlamaIndexHybridQueryView(APIView):
    """
    Execute a hybrid query combining schema understanding with SQL.
    
    This approach:
    1. Searches the schema to understand relevant tables/columns
    2. Uses context to guide SQL generation
    3. Executes SQL and synthesizes a comprehensive response
    
    POST body:
    {
        "question": "Compare customer behavior across different product categories"
    }
    """
    
    def post(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        question = request.data.get('question', '')
        if not question:
            return Response(
                {"error": "Question is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            result = llamaindex_service.hybrid_query(datastore, question)
            
            return Response({
                "success": result.success,
                "answer": result.answer,
                "sql_query": result.sql_query,
                "source_nodes": result.source_nodes,
                "metadata": result.metadata,
                "execution_time_ms": result.execution_time_ms,
                "error": result.error,
            }, status=status.HTTP_200_OK if result.success else status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except Exception as e:
            logger.exception("Hybrid query failed")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LlamaIndexClearCacheView(APIView):
    """
    Clear LlamaIndex caches for a datastore.
    
    This clears:
    - Query engine cache
    - Schema index cache
    - Query result cache
    """
    
    def post(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        try:
            llamaindex_service.clear_cache(str(datastore.id))
            
            return Response({
                "success": True,
                "message": f"Cleared LlamaIndex cache for datastore {datastore.id}",
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Failed to clear cache")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LlamaIndexBuildIndexView(APIView):
    """
    Build or rebuild the schema vector index for a datastore.
    
    This creates a semantic search index over the database schema,
    enabling intelligent table/column discovery.
    """
    
    def post(self, request, *args, **kwargs):
        if not LLAMAINDEX_AVAILABLE:
            return Response({
                "error": "LlamaIndex is not available",
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        # Clear existing cache to force rebuild
        llamaindex_service.clear_cache(str(datastore.id))
        
        try:
            # Build schema index
            index = llamaindex_service.create_schema_index(datastore)
            
            if index is None:
                return Response({
                    "success": False,
                    "message": "Failed to build schema index. Make sure the datastore has tables.",
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Get table count for confirmation
            table_count = datastore.tables.count()
            
            return Response({
                "success": True,
                "message": f"Built schema index for {table_count} tables",
                "datastore_id": str(datastore.id),
                "tables_indexed": table_count,
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.exception("Failed to build index")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


from .models import AnalyticsDashboard
from .serializers import AnalyticsDashboardSerializer
from .services.llm_client import gemini_client

class DataStoreDashboardAIView(APIView):
    """
    Generate an AI dashboard configuration.
    Ask LLM to recommend charts based on schema.
    """
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        user_query = request.data.get("question", "Analyze key trends in this data")
        
        try:
            # 1. Prepare schema payload
            tables = TableProfileSerializer(datastore.tables.all(), many=True).data
            if not tables and datastore.is_online_database:
                 # If no local profiles, try to get basic list (simplified for speed)
                 config = parse_connection_string(datastore.connection_string)
                 tables_basic = list_tables(config, str(datastore.id))
                 # Fetch full schema for first 5 tables only to avoid timeout
                 full_tables = []
                 for t in tables_basic[:5]:
                     cols = get_table_schema(config, t['table_name'], str(datastore.id))
                     col_dict = {c['name']: c['type'] for c in cols}
                     full_tables.append({"table_name": t['table_name'], "column_details": col_dict})
                 tables = full_tables

            payload = {
                "tables": tables,
                "user_query": user_query,
                "db_type": datastore.db_type or "sqlite",
                "is_online": datastore.is_online_database
            }
            
            # 2. Call LLM
            llm_response = gemini_client.generate_dashboard_config(payload)
            config = llm_response.parsed
            
            # 3. Return suggested config (frontend will render previews)
            return Response({
                "success": True,
                "config": config
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Failed to generate dashboard")
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataStoreDashboardListView(generics.ListCreateAPIView):
    """List or Create saved dashboards for a datastore."""
    serializer_class = AnalyticsDashboardSerializer
    
    def get_queryset(self):
        datastore_id = self.kwargs["id"]
        return AnalyticsDashboard.objects.filter(datastore_id=datastore_id)

    def perform_create(self, serializer):
        datastore = generics.get_object_or_404(DataStore, id=self.kwargs["id"])
        serializer.save(datastore=datastore)


class DashboardDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Get, Update, Delete a specific dashboard."""
    queryset = AnalyticsDashboard.objects.all()
    serializer_class = AnalyticsDashboardSerializer
    lookup_field = "id"


# =============================================================================
# CELERY TASK MANAGEMENT VIEWS
# =============================================================================

class CeleryTaskStatusView(APIView):
    """
    Get the status of a Celery background task with progress tracking.
    
    Returns task status, progress info, result (if complete), or error (if failed).
    Useful for polling task status from the frontend with progress bar updates.
    
    GET /api/tasks/{task_id}/status/
    
    Response (in progress):
    {
        "task_id": "abc123...",
        "status": "PROGRESS",
        "ready": false,
        "progress": {
            "current": 45,
            "total": 100,
            "percent": 45,
            "step": "Processing Tables",
            "message": "Scanning: users (5/10)",
            "eta_seconds": 30,
            "details": {"current_table": "users"}
        }
    }
    
    Response (completed):
    {
        "task_id": "abc123...",
        "status": "SUCCESS",
        "ready": true,
        "successful": true,
        "result": {...}
    }
    """
    
    def get(self, request, *args, **kwargs):
        task_id = kwargs.get('task_id')
        
        if not task_id:
            return Response(
                {"error": "task_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from celery.result import AsyncResult
            
            result = AsyncResult(task_id)
            
            response = {
                'task_id': task_id,
                'status': result.status,
                'ready': result.ready(),
                'successful': result.successful() if result.ready() else None,
            }
            
            # Include progress information for running tasks
            if result.state == 'PROGRESS':
                info = result.info or {}
                response['progress'] = {
                    'current': info.get('current', 0),
                    'total': info.get('total', 0),
                    'percent': info.get('percent', 0),
                    'step': info.get('step', 'Processing'),
                    'message': info.get('message', ''),
                    'eta_seconds': info.get('eta_seconds', 0),
                    'datastore_id': info.get('datastore_id'),
                    'datastore_name': info.get('datastore_name'),
                    'details': info.get('details', {}),
                }
            elif result.state == 'STARTED':
                # Task just started
                response['progress'] = {
                    'current': 0,
                    'total': 100,
                    'percent': 0,
                    'step': 'Starting',
                    'message': 'Task is starting...',
                }
            elif result.state == 'PENDING':
                # Task is queued but not yet started
                response['progress'] = {
                    'current': 0,
                    'total': 100,
                    'percent': 0,
                    'step': 'Queued',
                    'message': 'Waiting for worker...',
                }
            elif result.ready():
                if result.successful():
                    response['result'] = result.result
                    response['progress'] = {
                        'current': 100,
                        'total': 100,
                        'percent': 100,
                        'step': 'Complete',
                        'message': 'Task completed successfully!',
                    }
                else:
                    response['error'] = str(result.result)
                    response['progress'] = {
                        'current': 0,
                        'total': 100,
                        'percent': 0,
                        'step': 'Failed',
                        'message': str(result.result),
                    }
            
            return Response(response, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception(f"Failed to get task status: {task_id}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreAsyncIndexView(APIView):
    """
    Trigger async background indexing for a datastore.
    
    This immediately returns a task_id that can be used to poll for status.
    The actual indexing runs in a Celery worker process.
    
    POST /api/datastores/{id}/index-async/
    
    Response:
    {
        "message": "Indexing started in background",
        "task_id": "abc123...",
        "datastore_id": "...",
        "status_url": "/api/tasks/abc123.../status/"
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        try:
            # Import Celery tasks
            from .tasks import index_datastore_task, index_online_datastore_task
            
            # Choose the appropriate task
            if datastore.is_online_database:
                result = index_online_datastore_task.delay(str(datastore.id))
                task_type = "online_indexing"
            else:
                result = index_datastore_task.delay(str(datastore.id))
                task_type = "local_indexing"
            
            logger.info(f"Started async {task_type} for datastore: {datastore.id}, task_id: {result.id}")
            
            return Response({
                "message": "Indexing started in background",
                "task_id": result.id,
                "task_type": task_type,
                "datastore_id": str(datastore.id),
                "datastore_name": datastore.name,
                "status_url": f"/api/tasks/{result.id}/status/",
            }, status=status.HTTP_202_ACCEPTED)
            
        except ImportError as e:
            # Celery not available, fall back to synchronous
            logger.warning(f"Celery not available: {e}. Running synchronously.")
            
            if datastore.is_online_database:
                from .services.operations import index_online_datastore
                result = index_online_datastore(datastore)
            else:
                from .services.operations import reindex_datastore
                reindex_datastore(datastore)
                result = {"success": True}
            
            return Response({
                "message": "Indexing completed (sync mode)",
                "result": result,
                "sync_mode": True,
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception(f"Failed to start async indexing: {datastore.id}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreAsyncQueryView(APIView):
    """
    Execute a query in the background for potentially slow operations.
    
    Useful for:
    - Large result sets (1M+ rows)
    - Complex JOINs across many tables
    - Long-running aggregations
    
    POST /api/datastores/{id}/query-async/
    
    Body: {"question": "...", "related_datastores": [...]}
    
    Response:
    {
        "message": "Query started in background",
        "task_id": "abc123...",
        "status_url": "/api/tasks/abc123.../status/"
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        question = request.data.get("question", "")
        related_ids = request.data.get("related_datastores", [])
        
        if not question:
            return Response(
                {"error": "question is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from .tasks import execute_large_query_task
            
            result = execute_large_query_task.delay(
                str(datastore.id),
                question,
                related_ids,
            )
            
            logger.info(f"Started async query for datastore: {datastore.id}, task_id: {result.id}")
            
            return Response({
                "message": "Query started in background",
                "task_id": result.id,
                "datastore_id": str(datastore.id),
                "question": question,
                "status_url": f"/api/tasks/{result.id}/status/",
            }, status=status.HTTP_202_ACCEPTED)
            
        except ImportError as e:
            # Celery not available, fall back to synchronous
            logger.warning(f"Celery not available: {e}. Running synchronously.")
            
            from .services.operations import ask_datastore
            result = ask_datastore(datastore, question, related_ids=related_ids)
            
            return Response({
                "message": "Query completed (sync mode)",
                "result": result,
                "sync_mode": True,
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception(f"Failed to start async query: {datastore.id}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DataStoreAsyncSchemaScanView(APIView):
    """
    Scan and cache the full schema of an online database in the background.
    
    This fetches table names, columns, row counts, and foreign keys.
    Useful for large online databases with 100+ tables.
    
    POST /api/datastores/{id}/scan-schema-async/
    
    Response:
    {
        "message": "Schema scan started in background",
        "task_id": "abc123...",
        "status_url": "/api/tasks/abc123.../status/"
    }
    """
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "This endpoint is only for online databases"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from .tasks import scan_online_schema_task
            
            result = scan_online_schema_task.delay(str(datastore.id))
            
            logger.info(f"Started async schema scan for datastore: {datastore.id}, task_id: {result.id}")
            
            return Response({
                "message": "Schema scan started in background",
                "task_id": result.id,
                "datastore_id": str(datastore.id),
                "datastore_name": datastore.name,
                "db_type": datastore.db_type,
                "status_url": f"/api/tasks/{result.id}/status/",
            }, status=status.HTTP_202_ACCEPTED)
            
        except ImportError as e:
            logger.warning(f"Celery not available: {e}")
            return Response(
                {"error": "Background task processing not available. Try the sync endpoint: POST /api/datastores/{id}/refresh/"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
            
        except Exception as e:
            logger.exception(f"Failed to start async schema scan: {datastore.id}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
