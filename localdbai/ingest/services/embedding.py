from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from typing import Iterable, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.exceptions import UnexpectedResponse
from sentence_transformers import SentenceTransformer

from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class EmbeddingEntry:
    id: str
    text: str
    metadata: dict


class EmbeddingManager:
    """
    Manages vector embeddings using Qdrant as the vector database.
    
    This is an alias file for backward compatibility.
    The main implementation is in embedding_manager.py
    """
    
    # Embedding dimension for all-MiniLM-L6-v2 model
    EMBEDDING_DIMENSION = 384
    
    def __init__(self) -> None:
        self._client: Optional[QdrantClient] = None
        self._model: Optional[SentenceTransformer] = None

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            qdrant_url = getattr(settings, 'QDRANT_URL', None)
            
            if qdrant_url:
                self._client = QdrantClient(url=qdrant_url)
            else:
                qdrant_path = getattr(settings, 'QDRANT_PATH', settings.BASE_DIR / 'storage' / 'qdrant')
                self._client = QdrantClient(path=str(qdrant_path))
        
        return self._client

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            model_name = getattr(settings, 'EMBEDDING_MODEL_NAME', 'sentence-transformers/all-MiniLM-L6-v2')
            self._model = SentenceTransformer(model_name)
        return self._model

    def _ensure_collection(self, name: str) -> None:
        try:
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]
            
            if name not in collection_names:
                self.client.create_collection(
                    collection_name=name,
                    vectors_config=models.VectorParams(
                        size=self.EMBEDDING_DIMENSION,
                        distance=models.Distance.COSINE,
                    ),
                )
        except Exception as e:
            logger.error(f"Failed to ensure collection {name}: {e}")
            raise

    def get_collection(self, name: str):
        self._ensure_collection(name)
        return name

    def delete_collection(self, name: str) -> None:
        try:
            self.client.delete_collection(collection_name=name)
        except UnexpectedResponse as e:
            if "doesn't exist" in str(e) or "not found" in str(e).lower():
                pass
            else:
                logger.warning(f"Error deleting collection {name}: {e}")
        except Exception as e:
            logger.warning(f"Error deleting collection {name}: {e}")

    def upsert_entries(self, collection_name: str, entries: Iterable[EmbeddingEntry]) -> None:
        entries_list = list(entries)
        if not entries_list:
            return
        
        self._ensure_collection(collection_name)
        
        documents = [entry.text for entry in entries_list]
        
        valid_entries = []
        valid_documents = []
        for entry, doc in zip(entries_list, documents):
            if doc and len(doc.strip()) > 0:
                valid_entries.append(entry)
                valid_documents.append(doc)
        
        if not valid_entries:
            return
        
        embeddings = self.model.encode(valid_documents).tolist()
        
        points = []
        for i, (entry, embedding) in enumerate(zip(valid_entries, embeddings)):
            if len(embedding) != self.EMBEDDING_DIMENSION:
                continue
            
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, entry.id))
            
            payload = {
                "original_id": entry.id,
                "document": entry.text,
                **entry.metadata,
            }
            
            points.append(models.PointStruct(
                id=point_id,
                vector=embedding,
                payload=payload,
            ))
        
        if points:
            batch_size = 100
            for i in range(0, len(points), batch_size):
                batch = points[i:i + batch_size]
                self.client.upsert(
                    collection_name=collection_name,
                    points=batch,
                )

    def similarity_search(
        self, collection_name: str, query: str, top_k: int = 5
    ) -> List[dict]:
        try:
            self._ensure_collection(collection_name)
            query_embedding = self.model.encode([query])[0].tolist()
            
            if len(query_embedding) != self.EMBEDDING_DIMENSION:
                return []
            
            results = self.client.search(
                collection_name=collection_name,
                query_vector=query_embedding,
                limit=top_k,
                with_payload=True,
            )
            
            formatted_results = []
            for result in results:
                payload = result.payload or {}
                formatted_results.append({
                    "id": payload.get("original_id", str(result.id)),
                    "document": payload.get("document", ""),
                    "metadata": {k: v for k, v in payload.items() if k not in ["original_id", "document"]},
                    "distance": 1 - result.score,
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Similarity search failed: {e}")
            return []

    def to_serializable(self, entry: EmbeddingEntry) -> dict:
        return {
            "id": entry.id,
            "document": entry.text,
            "metadata": json.loads(json.dumps(entry.metadata)),
        }


embedding_manager = EmbeddingManager()

