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
    
    Qdrant is a high-performance vector database that provides:
    - Fast similarity search
    - Persistent storage
    - Filtering capabilities
    - Docker-friendly deployment
    """
    
    # Embedding dimension for all-MiniLM-L6-v2 model
    EMBEDDING_DIMENSION = 384
    
    def __init__(self) -> None:
        self._client: Optional[QdrantClient] = None
        self._model: Optional[SentenceTransformer] = None

    @property
    def client(self) -> QdrantClient:
        """
        Lazy initialization of Qdrant client.
        
        Supports both:
        - Docker mode: connects to qdrant container via QDRANT_URL
        - Local mode: uses local file storage at QDRANT_PATH
        """
        if self._client is None:
            # Check for Docker/remote Qdrant first
            qdrant_url = getattr(settings, 'QDRANT_URL', None)
            
            if qdrant_url:
                # Docker mode: connect to Qdrant server
                logger.info(f"Connecting to Qdrant server at: {qdrant_url}")
                self._client = QdrantClient(url=qdrant_url)
            else:
                # Local mode: use file-based storage
                qdrant_path = getattr(settings, 'QDRANT_PATH', settings.BASE_DIR / 'storage' / 'qdrant')
                logger.info(f"Using local Qdrant storage at: {qdrant_path}")
                self._client = QdrantClient(path=str(qdrant_path))
        
        return self._client

    @property
    def model(self) -> SentenceTransformer:
        """Lazy initialization of embedding model."""
        if self._model is None:
            model_name = getattr(settings, 'EMBEDDING_MODEL_NAME', 'sentence-transformers/all-MiniLM-L6-v2')
            logger.info(f"Loading embedding model: {model_name}")
            self._model = SentenceTransformer(model_name)
        return self._model

    def _ensure_collection(self, name: str) -> None:
        """Ensure a collection exists, creating it if necessary."""
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]
            
            if name not in collection_names:
                # Create collection with proper vector configuration
                self.client.create_collection(
                    collection_name=name,
                    vectors_config=models.VectorParams(
                        size=self.EMBEDDING_DIMENSION,
                        distance=models.Distance.COSINE,
                    ),
                )
                logger.info(f"Created Qdrant collection: {name}")
        except UnexpectedResponse as e:
            # If collection already exists (409), that's OK
            if "already exists" in str(e).lower():
                logger.debug(f"Collection {name} already exists, continuing")
            else:
                logger.error(f"Failed to ensure collection {name}: {e}")
                raise
        except Exception as e:
            logger.error(f"Failed to ensure collection {name}: {e}")
            raise

    def get_collection(self, name: str):
        """Get or create a collection. Returns the collection name for compatibility."""
        self._ensure_collection(name)
        return name

    def delete_collection(self, name: str) -> None:
        """Delete a collection if it exists."""
        try:
            self.client.delete_collection(collection_name=name)
            logger.info(f"Deleted Qdrant collection: {name}")
        except UnexpectedResponse as e:
            # Collection doesn't exist, that's fine
            if "doesn't exist" in str(e) or "not found" in str(e).lower():
                logger.debug(f"Collection {name} doesn't exist, nothing to delete")
            else:
                logger.warning(f"Error deleting collection {name}: {e}")
        except Exception as e:
            logger.warning(f"Error deleting collection {name}: {e}")

    def upsert_entries(self, collection_name: str, entries: Iterable[EmbeddingEntry]) -> None:
        """
        Insert or update embedding entries into a collection.
        
        Args:
            collection_name: Name of the collection
            entries: Iterable of EmbeddingEntry objects
        """
        entries_list = list(entries)
        if not entries_list:
            return
        
        # Ensure collection exists
        self._ensure_collection(collection_name)
        
        # Prepare data
        documents = [entry.text for entry in entries_list]
        
        # Filter out empty documents to prevent 0-dimension vectors
        valid_entries = []
        valid_documents = []
        for entry, doc in zip(entries_list, documents):
            if doc and len(doc.strip()) > 0:
                valid_entries.append(entry)
                valid_documents.append(doc)
            else:
                logger.warning(f"Skipping entry with empty text: {entry.id}")
        
        if not valid_entries:
            logger.warning("No valid entries to upsert after filtering empty documents")
            return
        
        # Generate embeddings
        embeddings = self.model.encode(valid_documents).tolist()
        
        # Validate embedding dimensions
        for i, (entry, embedding) in enumerate(zip(valid_entries, embeddings)):
            if len(embedding) != self.EMBEDDING_DIMENSION:
                logger.error(f"Invalid embedding dimension for {entry.id}: got {len(embedding)}, expected {self.EMBEDDING_DIMENSION}")
                # Skip this entry
                continue
        
        # Create points for Qdrant
        points = []
        for i, (entry, embedding) in enumerate(zip(valid_entries, embeddings)):
            if len(embedding) != self.EMBEDDING_DIMENSION:
                continue
            
            # Generate a UUID from the entry ID for Qdrant
            # Qdrant requires either UUID or integer IDs
            point_id = self._generate_uuid_from_string(entry.id)
            
            # Store original ID in payload for retrieval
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
            # Upsert in batches of 100 for better performance
            batch_size = 100
            for i in range(0, len(points), batch_size):
                batch = points[i:i + batch_size]
                self.client.upsert(
                    collection_name=collection_name,
                    points=batch,
                )
            logger.info(f"Upserted {len(points)} entries to collection {collection_name}")

    def _generate_uuid_from_string(self, s: str) -> str:
        """Generate a deterministic UUID from a string."""
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, s))

    def similarity_search(
        self, collection_name: str, query: str, top_k: int = 5
    ) -> List[dict]:
        """
        Perform similarity search in a collection.
        
        Args:
            collection_name: Name of the collection to search
            query: Query text
            top_k: Number of results to return
            
        Returns:
            List of dictionaries with id, document, metadata, and distance
        """
        try:
            # Ensure collection exists
            self._ensure_collection(collection_name)
            
            # Generate query embedding
            query_embedding = self.model.encode([query])[0].tolist()
            
            # Validate embedding dimension
            if len(query_embedding) != self.EMBEDDING_DIMENSION:
                logger.error(f"Invalid query embedding dimension: {len(query_embedding)}")
                return []
            
            # Search in Qdrant
            results = self.client.search(
                collection_name=collection_name,
                query_vector=query_embedding,
                limit=top_k,
                with_payload=True,
            )
            
            # Format results to match the expected interface
            formatted_results = []
            for result in results:
                payload = result.payload or {}
                formatted_results.append({
                    "id": payload.get("original_id", str(result.id)),
                    "document": payload.get("document", ""),
                    "metadata": {k: v for k, v in payload.items() if k not in ["original_id", "document"]},
                    "distance": 1 - result.score,  # Convert cosine similarity to distance
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Similarity search failed: {e}")
            return []

    def to_serializable(self, entry: EmbeddingEntry) -> dict:
        """Convert an EmbeddingEntry to a JSON-serializable dictionary."""
        return {
            "id": entry.id,
            "document": entry.text,
            "metadata": json.loads(json.dumps(entry.metadata)),
        }

    def get_collection_info(self, collection_name: str) -> Optional[dict]:
        """Get information about a collection."""
        try:
            info = self.client.get_collection(collection_name=collection_name)
            return {
                "name": collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status.value if hasattr(info.status, 'value') else str(info.status),
            }
        except Exception as e:
            logger.error(f"Failed to get collection info for {collection_name}: {e}")
            return None


# Global instance
embedding_manager = EmbeddingManager()

