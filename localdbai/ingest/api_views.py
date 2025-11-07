from __future__ import annotations

import logging

from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import DataStore
from .serializers import (
    DataStoreSerializer,
    QuerySerializer,
    UploadSerializer,
)
from .services.operations import ask_datastore, ingest_sqlite


logger = logging.getLogger(__name__)


class DataStoreListView(generics.ListAPIView):
    queryset = DataStore.objects.prefetch_related("tables").all()
    serializer_class = DataStoreSerializer


class DataStoreDetailView(generics.RetrieveAPIView):
    queryset = DataStore.objects.prefetch_related("tables").all()
    serializer_class = DataStoreSerializer
    lookup_field = "id"

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context


class DataStoreDeleteView(APIView):
    def delete(self, request, *args, **kwargs):
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        datastore.db_file.delete(save=False)
        datastore.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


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

