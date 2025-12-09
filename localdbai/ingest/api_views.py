from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from django.http import FileResponse
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound, ValidationError

from .models import DataStore
from .serializers import (
    DataStoreSerializer,
    QuerySerializer,
    UploadSerializer,
    TableProfileSerializer,
)
from .services.operations import ask_datastore, ingest_sqlite
from .services.sqlite_inspector import count_rows, fetch_table_rows, sqlite_connection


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
        
        status_code = status.HTTP_200_OK if health_status["status"] == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(health_status, status=status_code)


class DataStoreListView(generics.ListAPIView):
    queryset = DataStore.objects.prefetch_related("tables").all()
    serializer_class = DataStoreSerializer
    
    def list(self, request, *args, **kwargs):
        # Refresh row counts if requested
        refresh = request.query_params.get("refresh", "false").lower() == "true"
        if refresh:
            datastores = self.get_queryset()
            for datastore in datastores:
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
        logger.info(f"Delete request received for DataStore: {datastore_name} (ID: {datastore_id})")
        
        try:
            # The actual cleanup happens in the pre_delete signal
            # We just need to call delete() and Django handles the rest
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
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        tables = datastore.tables.all()
        
        # Get fresh row counts from the actual database
        refresh = request.query_params.get("refresh", "false").lower() == "true"
        if refresh:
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
        return Response(serializer.data, status=status.HTTP_200_OK)


class DataStoreTableRowsView(APIView):
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        table_name = kwargs["table_name"]
        try:
            profile = datastore.tables.get(table_name=table_name)
        except datastore.tables.model.DoesNotExist as exc:
            raise NotFound("Table not found") from exc

        limit = self._parse_int_param(request.query_params.get("limit"))
        offset = self._parse_int_param(request.query_params.get("offset"), default=0)
        order_by = request.query_params.get("order_by")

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

        return Response(
            {
                "table": table_name,
                "rows": rows,
                "returned_count": len(rows),
                "total_count": profile.row_count,
            },
            status=status.HTTP_200_OK,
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


class DataStoreDownloadView(APIView):
    def get(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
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

