from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass
from typing import Iterable, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.exceptions import UnexpectedResponse, ResponseHandlingException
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
    Robust vector embedding manager using Qdrant as the vector database.
    
    Features:
    - Automatic retry logic for transient failures
    - Connection health checks and reconnection
    - Smart batch processing with size optimization
    - Comprehensive error handling and logging
    - Empty text and dimension validation
    - Progress tracking for large operations
    """
    
    # Embedding dimension for all-MiniLM-L6-v2 model
    EMBEDDING_DIMENSION = 384
    
    # Retry configuration
    MAX_RETRIES = 3
    RETRY_DELAY = 1.0  # seconds
    RETRY_BACKOFF = 2.0  # exponential backoff multiplier
    
    # Batch configuration
    DEFAULT_BATCH_SIZE = 50  # Reduced for better reliability
    MIN_TEXT_LENGTH = 3  # Minimum text length to consider valid
    
    def __init__(self) -> None:
        self._client: Optional[QdrantClient] = None
        self._model: Optional[SentenceTransformer] = None
        self._connection_verified = False

    @property
    def client(self) -> QdrantClient:
        """
        Lazy initialization of Qdrant client with health check.
        
        Supports both:
        - Docker mode: connects to qdrant container via QDRANT_URL
        - Local mode: uses local file storage at QDRANT_PATH
        """
        if self._client is None or not self._connection_verified:
            qdrant_url = getattr(settings, 'QDRANT_URL', None)
            
            for attempt in range(self.MAX_RETRIES):
                try:
                    if qdrant_url:
                        # Docker mode: connect to Qdrant server
                        logger.info(f"Connecting to Qdrant server at: {qdrant_url}")
                        self._client = QdrantClient(
                            url=qdrant_url,
                            timeout=30,  # 30 second timeout
                            prefer_grpc=False,  # Use HTTP for better compatibility
                        )
                    else:
                        # Local mode: use file-based storage
                        qdrant_path = getattr(settings, 'QDRANT_PATH', settings.BASE_DIR / 'storage' / 'qdrant')
                        qdrant_path.mkdir(parents=True, exist_ok=True)  # Ensure directory exists
                        logger.info(f"Using local Qdrant storage at: {qdrant_path}")
                        self._client = QdrantClient(path=str(qdrant_path))
                    
                    # Verify connection by listing collections
                    self._client.get_collections()
                    self._connection_verified = True
                    logger.info("✅ Qdrant connection established successfully")
                    break
                    
                except Exception as e:
                    logger.warning(f"Qdrant connection attempt {attempt + 1}/{self.MAX_RETRIES} failed: {e}")
                    if attempt < self.MAX_RETRIES - 1:
                        time.sleep(self.RETRY_DELAY * (self.RETRY_BACKOFF ** attempt))
                    else:
                        logger.error("❌ Failed to connect to Qdrant after all retries")
                        raise ConnectionError(f"Could not establish Qdrant connection: {e}")
        
        return self._client

    @property
    def model(self) -> SentenceTransformer:
        """Lazy initialization of embedding model with error handling."""
        if self._model is None:
            model_name = getattr(settings, 'EMBEDDING_MODEL_NAME', 'sentence-transformers/all-MiniLM-L6-v2')
            try:
                logger.info(f"Loading embedding model: {model_name}")
                self._model = SentenceTransformer(model_name)
                logger.info(f"✅ Embedding model loaded successfully")
            except Exception as e:
                logger.error(f"❌ Failed to load embedding model: {e}")
                raise RuntimeError(f"Could not load embedding model '{model_name}': {e}")
        return self._model

    def _ensure_collection(self, name: str, max_retries: int = 3) -> None:
        """
        Ensure a collection exists, creating it if necessary with retry logic.
        
        Args:
            name: Collection name
            max_retries: Maximum number of retry attempts
        """
        for attempt in range(max_retries):
            try:
                # Check if collection exists
                collections = self.client.get_collections().collections
                collection_names = [c.name for c in collections]
                
                if name not in collection_names:
                    # Create collection with proper vector configuration
                    logger.info(f"Creating new Qdrant collection: {name}")
                    self.client.create_collection(
                        collection_name=name,
                        vectors_config=models.VectorParams(
                            size=self.EMBEDDING_DIMENSION,
                            distance=models.Distance.COSINE,
                        ),
                        # Add optimizers config for better performance
                        optimizers_config=models.OptimizersConfigDiff(
                            indexing_threshold=10000,
                        ),
                        # Set shard number for better distribution
                        shard_number=1,
                    )
                    # Wait for collection to be ready
                    time.sleep(0.5)
                    logger.info(f"✅ Created Qdrant collection: {name}")
                else:
                    logger.debug(f"Collection {name} already exists")
                
                return  # Success
                
            except UnexpectedResponse as e:
                # If collection already exists (409), that's OK
                if "already exists" in str(e).lower():
                    logger.debug(f"Collection {name} already exists (created concurrently)")
                    return
                else:
                    logger.warning(f"Unexpected response ensuring collection {name} (attempt {attempt + 1}/{max_retries}): {e}")
                    if attempt < max_retries - 1:
                        time.sleep(self.RETRY_DELAY * (self.RETRY_BACKOFF ** attempt))
                    else:
                        raise
                        
            except Exception as e:
                logger.warning(f"Error ensuring collection {name} (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(self.RETRY_DELAY * (self.RETRY_BACKOFF ** attempt))
                    # Reset connection verification to force reconnect
                    self._connection_verified = False
                else:
                    logger.error(f"❌ Failed to ensure collection {name} after {max_retries} attempts")
                    raise

    def get_collection(self, name: str):
        """Get or create a collection. Returns the collection name for compatibility."""
        self._ensure_collection(name)
        return name

    def delete_collection(self, name: str, max_retries: int = 3) -> None:
        """Delete a collection if it exists with retry logic."""
        for attempt in range(max_retries):
            try:
                self.client.delete_collection(collection_name=name)
                logger.info(f"✅ Deleted Qdrant collection: {name}")
                return
                
            except UnexpectedResponse as e:
                # Collection doesn't exist, that's fine
                if "doesn't exist" in str(e) or "not found" in str(e).lower():
                    logger.debug(f"Collection {name} doesn't exist, nothing to delete")
                    return
                else:
                    logger.warning(f"Error deleting collection {name} (attempt {attempt + 1}/{max_retries}): {e}")
                    if attempt < max_retries - 1:
                        time.sleep(self.RETRY_DELAY)
                    else:
                        logger.warning(f"⚠️ Could not delete collection {name}, continuing anyway")
                        
            except Exception as e:
                logger.warning(f"Error deleting collection {name} (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(self.RETRY_DELAY)
                else:
                    logger.warning(f"⚠️ Could not delete collection {name}, continuing anyway")

    def upsert_entries(self, collection_name: str, entries: Iterable[EmbeddingEntry]) -> None:
        """
        Insert or update embedding entries into a collection with robust error handling.
        
        Args:
            collection_name: Name of the collection
            entries: Iterable of EmbeddingEntry objects
        """
        entries_list = list(entries)
        if not entries_list:
            logger.warning("No entries provided for upsert")
            return
        
        logger.info(f"Starting upsert of {len(entries_list)} entries to collection '{collection_name}'")
        
        # Ensure collection exists
        self._ensure_collection(collection_name)
        
        # Prepare and validate data
        valid_entries = []
        valid_documents = []
        skipped_count = 0
        
        for entry in entries_list:
            doc = entry.text
            
            # Comprehensive validation
            if not doc:
                logger.warning(f"Skipping entry {entry.id}: empty text")
                skipped_count += 1
                continue
                
            doc_stripped = doc.strip()
            if len(doc_stripped) < self.MIN_TEXT_LENGTH:
                logger.warning(f"Skipping entry {entry.id}: text too short ({len(doc_stripped)} chars)")
                skipped_count += 1
                continue
            
            valid_entries.append(entry)
            valid_documents.append(doc_stripped)
        
        if skipped_count > 0:
            logger.warning(f"Skipped {skipped_count} invalid entries")
        
        if not valid_entries:
            logger.warning("No valid entries to upsert after filtering")
            return
        
        logger.info(f"Validated {len(valid_entries)} entries for embedding generation")
        
        # Generate embeddings with error handling
        try:
            embeddings = self.model.encode(
                valid_documents,
                show_progress_bar=len(valid_documents) > 100,
                batch_size=32,  # Optimize for speed
                normalize_embeddings=False,
            ).tolist()
            logger.info(f"✅ Generated {len(embeddings)} embeddings")
        except Exception as e:
            logger.error(f"❌ Failed to generate embeddings: {e}")
            raise RuntimeError(f"Embedding generation failed: {e}")
        
        # Validate embeddings and create points
        points = []
        invalid_count = 0
        
        for entry, embedding in zip(valid_entries, embeddings):
            # Validate embedding dimension
            if not embedding or len(embedding) != self.EMBEDDING_DIMENSION:
                logger.error(f"Invalid embedding dimension for {entry.id}: got {len(embedding) if embedding else 0}, expected {self.EMBEDDING_DIMENSION}")
                invalid_count += 1
                continue
            
            # Validate embedding values (check for NaN or Inf)
            if not all(isinstance(v, (int, float)) and abs(v) < 1e10 for v in embedding):
                logger.error(f"Invalid embedding values for {entry.id}")
                invalid_count += 1
                continue
            
            # Generate deterministic UUID
            point_id = self._generate_uuid_from_string(entry.id)
            
            # Create payload with all metadata
            payload = {
                "original_id": entry.id,
                "document": entry.text[:10000],  # Limit payload size
                **{k: v for k, v in entry.metadata.items() if self._is_json_serializable(v)},
            }
            
            points.append(models.PointStruct(
                id=point_id,
                vector=embedding,
                payload=payload,
            ))
        
        if invalid_count > 0:
            logger.warning(f"Skipped {invalid_count} entries with invalid embeddings")
        
        if not points:
            logger.error("No valid points to upsert after embedding validation")
            return
        
        logger.info(f"Prepared {len(points)} valid points for upsert")
        
        # Upsert in batches with retry logic
        batch_size = self.DEFAULT_BATCH_SIZE
        total_batches = (len(points) + batch_size - 1) // batch_size
        successful_batches = 0
        
        for batch_idx in range(0, len(points), batch_size):
            batch = points[batch_idx:batch_idx + batch_size]
            batch_num = (batch_idx // batch_size) + 1
            
            for attempt in range(self.MAX_RETRIES):
                try:
                    self.client.upsert(
                        collection_name=collection_name,
                        points=batch,
                        wait=True,  # Wait for operation to complete
                    )
                    successful_batches += 1
                    logger.info(f"✅ Upserted batch {batch_num}/{total_batches} ({len(batch)} points)")
                    break
                    
                except Exception as e:
                    logger.warning(f"Batch {batch_num}/{total_batches} failed (attempt {attempt + 1}/{self.MAX_RETRIES}): {e}")
                    if attempt < self.MAX_RETRIES - 1:
                        time.sleep(self.RETRY_DELAY * (self.RETRY_BACKOFF ** attempt))
                        # Reset connection on retry
                        self._connection_verified = False
                    else:
                        logger.error(f"❌ Failed to upsert batch {batch_num}/{total_batches} after all retries")
                        # Continue with next batch instead of failing entirely
        
        if successful_batches == total_batches:
            logger.info(f"✅ Successfully upserted all {len(points)} entries to collection '{collection_name}'")
        else:
            logger.warning(f"⚠️ Partial success: {successful_batches}/{total_batches} batches upserted")

    def _is_json_serializable(self, value) -> bool:
        """Check if a value is JSON serializable."""
        try:
            json.dumps(value)
            return True
        except (TypeError, ValueError):
            return False

    def _generate_uuid_from_string(self, s: str) -> str:
        """Generate a deterministic UUID from a string."""
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, s))

    def similarity_search(
        self, collection_name: str, query: str, top_k: int = 5
    ) -> List[dict]:
        """
        Perform similarity search in a collection with error handling.
        
        Args:
            collection_name: Name of the collection to search
            query: Query text
            top_k: Number of results to return
            
        Returns:
            List of dictionaries with id, document, metadata, and distance
        """
        if not query or len(query.strip()) < self.MIN_TEXT_LENGTH:
            logger.warning(f"Query too short: {len(query.strip())} chars")
            return []
        
        for attempt in range(self.MAX_RETRIES):
            try:
                # Ensure collection exists
                self._ensure_collection(collection_name)
                
                # Generate query embedding
                query_embedding = self.model.encode([query.strip()])[0].tolist()
                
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
                
                # Format results
                formatted_results = []
                for result in results:
                    payload = result.payload or {}
                    formatted_results.append({
                        "id": payload.get("original_id", str(result.id)),
                        "document": payload.get("document", ""),
                        "metadata": {k: v for k, v in payload.items() if k not in ["original_id", "document"]},
                        "distance": 1 - result.score,  # Convert cosine similarity to distance
                    })
                
                logger.info(f"✅ Similarity search returned {len(formatted_results)} results")
                return formatted_results
                
            except Exception as e:
                logger.warning(f"Similarity search attempt {attempt + 1}/{self.MAX_RETRIES} failed: {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.RETRY_DELAY)
                    self._connection_verified = False
                else:
                    logger.error(f"❌ Similarity search failed after all retries: {e}")
                    return []

    def to_serializable(self, entry: EmbeddingEntry) -> dict:
        """Convert an EmbeddingEntry to a JSON-serializable dictionary."""
        return {
            "id": entry.id,
            "document": entry.text,
            "metadata": {k: v for k, v in entry.metadata.items() if self._is_json_serializable(v)},
        }

    def get_collection_info(self, collection_name: str) -> Optional[dict]:
        """Get information about a collection with error handling."""
        for attempt in range(self.MAX_RETRIES):
            try:
                info = self.client.get_collection(collection_name=collection_name)
                return {
                    "name": collection_name,
                    "vectors_count": info.vectors_count,
                    "points_count": info.points_count,
                    "status": info.status.value if hasattr(info.status, 'value') else str(info.status),
                }
            except Exception as e:
                logger.warning(f"Failed to get collection info (attempt {attempt + 1}/{self.MAX_RETRIES}): {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.RETRY_DELAY)
                else:
                    logger.error(f"❌ Failed to get collection info for {collection_name}")
                    return None
    
    def health_check(self) -> bool:
        """Perform a health check on the Qdrant connection."""
        try:
            self.client.get_collections()
            logger.info("✅ Qdrant health check passed")
            return True
        except Exception as e:
            logger.error(f"❌ Qdrant health check failed: {e}")
            self._connection_verified = False
            return False


# Global instance
embedding_manager = EmbeddingManager()

