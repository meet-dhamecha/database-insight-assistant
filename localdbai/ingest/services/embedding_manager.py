from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Iterable, List

import chromadb
from chromadb.api import ClientAPI
from chromadb.config import Settings
from chromadb.errors import NotFoundError
from sentence_transformers import SentenceTransformer

from django.conf import settings


@dataclass
class EmbeddingEntry:
    id: str
    text: str
    metadata: dict


class EmbeddingManager:
    def __init__(self) -> None:
        self._client: ClientAPI | None = None
        self._model: SentenceTransformer | None = None

    @property
    def client(self) -> ClientAPI:
        if self._client is None:
            self._client = chromadb.PersistentClient(
                path=str(settings.EMBEDDING_STORAGE_PATH),
                settings=Settings(anonymized_telemetry=False),
            )
        return self._client

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
        return self._model

    def get_collection(self, name: str):
        return self.client.get_or_create_collection(name)

    def delete_collection(self, name: str) -> None:
        try:
            self.client.delete_collection(name)
        except (ValueError, NotFoundError):
            pass

    def upsert_entries(self, collection_name: str, entries: Iterable[EmbeddingEntry]) -> None:
        entries_list = list(entries)
        if not entries_list:
            return
        ids = [entry.id for entry in entries_list]
        documents = [entry.text for entry in entries_list]
        metadata = [entry.metadata for entry in entries_list]
        embeddings = self.model.encode(documents).tolist()
        collection = self.get_collection(collection_name)
        collection.upsert(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadata)

    def similarity_search(
        self, collection_name: str, query: str, top_k: int = 5
    ) -> List[dict]:
        collection = self.get_collection(collection_name)
        query_embedding = self.model.encode([query]).tolist()
        results = collection.query(query_embeddings=query_embedding, n_results=top_k)
        return [
            {
                "id": id_,
                "document": doc,
                "metadata": meta,
                "distance": dist,
            }
            for id_, doc, meta, dist in zip(
                results.get("ids", [[]])[0],
                results.get("documents", [[]])[0],
                results.get("metadatas", [[]])[0],
                results.get("distances", [[]])[0],
            )
        ]

    def to_serializable(self, entry: EmbeddingEntry) -> dict:
        return {
            "id": entry.id,
            "document": entry.text,
            "metadata": json.loads(json.dumps(entry.metadata)),
        }


embedding_manager = EmbeddingManager()

