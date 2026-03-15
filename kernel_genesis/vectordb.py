# kernel_genesis/vectordb.py
# ChromaDB vector store implementation for Genesis Engine.
# Implements TDD-2-Genesis.md Section 4 specifications.
"""ChromaDB vector store for world knowledge and NPC memories."""

from pathlib import Path
from typing import Any

import chromadb
import litellm
import numpy as np
from chromadb.api.types import EmbeddingFunction
from chromadb.config import Settings
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field

from kernel_api.config import load_chromadb_config, load_embedding_config


class LiteLLMEmbeddingFunction(EmbeddingFunction):
    """Custom embedding function using LiteLLM's unified embedding API."""

    def __init__(self, model: str = "qwen/qwen3-embedding-4b"):
        self._model = model

    def __call__(self, texts: list[str]) -> list[NDArray[Any]]:
        response = litellm.embedding(
            model=self._model,
            input=texts,
        )
        return [np.array(data["embedding"], dtype=np.float32) for data in response.data]

    @staticmethod
    def name() -> str:
        """Return the name of the embedding function for ChromaDB."""
        return "litellm"

    def get_config(self) -> dict[str, Any]:
        """Return the configuration for the embedding function for ChromaDB."""
        return {"model": self._model}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "LiteLLMEmbeddingFunction":
        """Build an instance from a configuration dictionary for ChromaDB."""
        return LiteLLMEmbeddingFunction(
            model=config.get("model", "qwen/qwen3-embedding-4b")
        )


class DocumentChunk(BaseModel):
    """Document chunk for vector storage."""

    model_config = ConfigDict(from_attributes=True)

    chunk_id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None
    collection: str


COLLECTIONS = [
    "world_lore",
    "npc_memories",
    "dialogue_history",
    "quest_knowledge",
    "semantic_objects",
    "npc_profiles",
]

_embedding_config = load_embedding_config()
EMBEDDING_MODEL = _embedding_config.model
EMBEDDING_DIMENSIONS = _embedding_config.dimensions
EMBEDDING_BATCH_SIZE = _embedding_config.batch_size

_chromadb_config = load_chromadb_config()
HNSW_M = _chromadb_config.hnsw_m
HNSW_EF_CONSTRUCTION = _chromadb_config.hnsw_ef_construction


class VectorStore:
    """ChromaDB vector store for semantic search and retrieval."""

    def __init__(
        self,
        persist_directory: str | None = None,
        ephemeral: bool = False,
    ) -> None:
        embedding_config = load_embedding_config()
        chromadb_config = load_chromadb_config()

        self._persist_directory = persist_directory or str(chromadb_config.persist_dir)
        self._ephemeral = ephemeral

        if ephemeral:
            self._client = chromadb.Client()
        else:
            Path(self._persist_directory).mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(
                path=self._persist_directory,
                settings=Settings(anonymized_telemetry=False),
            )

        self._embedding_function = LiteLLMEmbeddingFunction(
            model=embedding_config.model,
        )

        self._collections: dict[str, chromadb.Collection] = {}
        self._hnsw_m = chromadb_config.hnsw_m
        self._hnsw_ef_construction = chromadb_config.hnsw_ef_construction
        self._initialize_collections()

    def _initialize_collections(self) -> None:
        """Initialize all required collections with HNSW index."""
        metadata = {
            "hnsw:space": "cosine",
            "hnsw:M": self._hnsw_m,
            "hnsw:construction_ef": self._hnsw_ef_construction,
        }

        for collection_name in COLLECTIONS:
            collection = self._client.get_or_create_collection(
                name=collection_name,
                embedding_function=self._embedding_function,  # type: ignore[arg-type]
                metadata=metadata,
            )
            self._collections[collection_name] = collection

    def add_document(
        self,
        collection: str,
        document: str,
        metadata: dict[str, Any],
        id: str,
    ) -> bool:
        """Add a single document to a collection."""
        if collection not in self._collections:
            return False

        try:
            self._collections[collection].add(
                documents=[document],
                metadatas=[metadata],
                ids=[id],
            )
            return True
        except Exception as e:
            import logging

            logging.getLogger(__name__).warning(f"Failed to add document: {e}")
            return False

    def add_documents(
        self,
        collection: str,
        documents: list[dict[str, Any]],
    ) -> int:
        """Add multiple documents to a collection. Returns count added."""
        if collection not in self._collections or not documents:
            return 0

        ids = []
        texts = []
        metadatas = []

        for doc in documents:
            if "id" in doc and "document" in doc:
                ids.append(doc["id"])
                texts.append(doc["document"])
                metadatas.append(doc.get("metadata", {}))

        if not ids:
            return 0

        try:
            self._collections[collection].add(
                documents=texts,
                metadatas=metadatas,
                ids=ids,
            )
            return len(ids)
        except Exception:
            return 0

    def query(
        self,
        collection: str,
        query_text: str,
        n_results: int = 5,
        filter: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Query a collection for similar documents."""
        if collection not in self._collections:
            return []

        try:
            results = self._collections[collection].query(
                query_texts=[query_text],
                n_results=n_results,
                where=filter,
            )

            documents = []
            if results and results.get("ids") and results["ids"][0]:
                ids = results["ids"][0]
                # Type assertions for mypy - chromadb returns optional nested lists
                docs_list = results.get("documents")
                docs = docs_list[0] if docs_list else []
                metadatas_list = results.get("metadatas")
                metadatas = metadatas_list[0] if metadatas_list else []
                distances_list = results.get("distances")
                distances = distances_list[0] if distances_list else []

                for i, doc_id in enumerate(ids):
                    documents.append(
                        {
                            "id": doc_id,
                            "document": docs[i] if docs else None,
                            "metadata": metadatas[i] if metadatas else {},
                            "distance": distances[i] if distances else None,
                        }
                    )

            return documents
        except Exception:
            return []

    def delete_document(self, collection: str, id: str) -> bool:
        """Delete a document from a collection by ID."""
        if collection not in self._collections:
            return False

        try:
            self._collections[collection].delete(ids=[id])
            return True
        except Exception:
            return False

    def get_collection_stats(self, collection: str) -> dict[str, Any]:
        """Get statistics for a collection."""
        if collection not in self._collections:
            return {"count": 0, "name": collection}

        try:
            count = self._collections[collection].count()
            return {
                "name": collection,
                "count": count,
            }
        except Exception:
            return {"count": 0, "name": collection}

    def clear_collection(self, collection: str) -> bool:
        """Clear all documents from a collection."""
        if collection not in self._collections:
            return False

        try:
            all_ids = self._collections[collection].get()["ids"]
            if all_ids:
                self._collections[collection].delete(ids=all_ids)
            return True
        except Exception:
            return False

    def get_collection(self, collection: str) -> chromadb.Collection | None:
        """Get a ChromaDB collection by name."""
        return self._collections.get(collection)
