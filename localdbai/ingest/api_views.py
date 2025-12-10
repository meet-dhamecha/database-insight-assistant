from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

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
        for file_obj in serializer.validated_data["files"]:
            try:
                datastore = ingest_sqlite(file_obj)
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
        return Response({"datastores": datastores, "errors": errors}, status=http_status)


class DataStoreConnectView(APIView):
    """
    Connect to an online database using a connection string.
    
    Supports: PostgreSQL, MySQL, Microsoft SQL Server
    """
    
    def post(self, request, *args, **kwargs):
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
            
            # Test the connection
            success, message = test_connection(connection_string)
            if not success:
                return Response(
                    {"error": f"Connection failed: {message}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Get database info
            try:
                db_info = get_database_info(config)
            except Exception:
                db_info = {}
            
            # Get table list
            tables_data = list_tables(config)
            
            # Create the datastore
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
                    'db_version': db_info.get('version', 'Unknown'),
                    'table_count': len(tables_data),
                    'total_rows': sum(t.get('row_count', 0) for t in tables_data),
                }
            )
            
            # Create TableProfile entries for each table
            for table_data in tables_data:
                table_name = table_data['table_name']
                try:
                    columns = get_table_schema(config, table_name)
                    column_details = [
                        {
                            'name': col['name'],
                            'type': col['type'],
                            'nullable': col.get('nullable', True),
                        }
                        for col in columns
                    ]
                except Exception as e:
                    logger.warning(f"Failed to get schema for {table_name}: {e}")
                    column_details = []
                
                TableProfile.objects.create(
                    datastore=datastore,
                    table_name=table_name,
                    row_count=table_data.get('row_count', 0),
                    column_details=column_details,
                    schema_sql=f"-- {db_type.upper()} table",
                )
            
            logger.info(f"Connected to online database: {name} ({db_type})")
            
            return Response(
                {
                    "datastore": DataStoreSerializer(datastore, context={"request": request}).data,
                    "message": f"Successfully connected to {db_type} database",
                    "tables_count": len(tables_data),
                },
                status=status.HTTP_201_CREATED
            )
            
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
                    # New table
                    columns = get_table_schema(config, table_name, str(datastore.id))
                    TableProfile.objects.create(
                        datastore=datastore,
                        table_name=table_name,
                        row_count=table_data.get('row_count', 0),
                        column_details=[{'name': c['name'], 'type': c['type']} for c in columns],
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
        """Handle row fetching for online databases."""
        if not DB_CONNECTION_AVAILABLE:
            return Response(
                {"error": "Online database support not available"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        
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
            
            return Response({
                "source": "online",
                "db_type": datastore.db_type,
                "table": table_name,
                "rows": result['rows'],
                "columns": result['columns'],
                "returned_count": len(result['rows']),
                "total_count": result['total_count'],
                "pagination": result['pagination'],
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
    """Execute a SQL query on an online database."""
    
    def post(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        if not datastore.is_online_database:
            return Response(
                {"error": "This endpoint is only for online databases. Use the AI query endpoint for local files."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not DB_CONNECTION_AVAILABLE:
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
                {"error": "Only SELECT queries are allowed"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            config = parse_connection_string(datastore.connection_string)
            result = execute_query(config, sql, limit, str(datastore.id))
            
            return Response({
                "source": "online",
                "db_type": datastore.db_type,
                "sql": sql,
                "rows": result['rows'],
                "columns": result['columns'],
                "row_count": result['row_count'],
            })
            
        except Exception as e:
            logger.exception("Query execution failed")
            return Response(
                {"error": str(e)},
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
