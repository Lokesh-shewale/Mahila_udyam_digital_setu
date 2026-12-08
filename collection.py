"""
Vector Database Collections Abstraction.

CURRENT ARCHITECTURE: PostgreSQL Full-Text Search (FTS)

This project uses PostgreSQL FTS as the primary retrieval mechanism for RAG.
Vector databases and their collections/indexes are NOT currently used.

This module exists to:
1. Document the architectural decision
2. Provide a clean abstraction for collection management if vector search is needed in the future
3. Prevent accidental introduction of vector DB collection logic

DO NOT:
- Create fake collections or indexes
- Implement collection management for Pinecone, Chroma, FAISS, Weaviate, etc.
- Connect directly to PostgreSQL from this module

The retrieval flow is:
User Question → AI Retrieval → Backend Knowledge Search API → PostgreSQL FTS → Results

See rag/retrieval.py for the retrieval abstraction.
See vector_db/client.py for the client abstraction.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from enum import Enum
from abc import ABC, abstractmethod


class VectorDBNotConfiguredError(RuntimeError):
    """Raised when vector database operations are attempted but not configured."""
    pass


class DistanceMetric(str, Enum):
    """Distance metrics for vector similarity (future use)."""
    COSINE = "cosine"
    EUCLIDEAN = "euclidean"
    DOT_PRODUCT = "dot_product"


@dataclass
class CollectionConfig:
    """Configuration for a vector collection (future use)."""
    name: str
    dimension: int
    distance_metric: DistanceMetric = DistanceMetric.COSINE
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class CollectionInfo:
    """Information about a vector collection (future use)."""
    name: str
    dimension: int
    distance_metric: DistanceMetric
    vector_count: int
    metadata: Dict[str, Any]
    created_at: Optional[str] = None


class VectorCollectionManager(ABC):
    """
    Abstract vector collection manager.

    NOT IMPLEMENTED - PostgreSQL FTS is used instead.

    If vector search becomes necessary, implement this interface
    for collection lifecycle management.
    """

    @abstractmethod
    async def create_collection(self, config: CollectionConfig) -> bool:
        """
        Create a new vector collection.

        NOT IMPLEMENTED - Use PostgreSQL FTS via backend API.
        """
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "This project uses PostgreSQL FTS for retrieval. "
            "Collections are managed via backend knowledge API."
        )

    @abstractmethod
    async def delete_collection(self, name: str) -> bool:
        """Delete a vector collection. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")

    @abstractmethod
    async def list_collections(self) -> List[CollectionInfo]:
        """List all vector collections. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")

    @abstractmethod
    async def get_collection(self, name: str) -> Optional[CollectionInfo]:
        """Get collection info by name. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")

    @abstractmethod
    async def collection_exists(self, name: str) -> bool:
        """Check if collection exists. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")

    @abstractmethod
    async def get_collection_stats(self, name: str) -> Dict[str, Any]:
        """Get collection statistics. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")


class NoOpVectorCollectionManager(VectorCollectionManager):
    """
    No-op vector collection manager that raises clear errors.

    Use this when vector DB collections are not needed (current architecture).
    """

    async def create_collection(self, config: CollectionConfig) -> bool:
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "Current architecture uses PostgreSQL FTS via backend API. "
            "Do not add vector DB dependencies without architectural review."
        )

    async def delete_collection(self, name: str) -> bool:
        raise VectorDBNotConfiguredError("Vector database not configured.")

    async def list_collections(self) -> List[CollectionInfo]:
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "Current architecture uses PostgreSQL FTS via backend API. "
            "Knowledge collections are managed via backend API."
        )

    async def get_collection(self, name: str) -> Optional[CollectionInfo]:
        raise VectorDBNotConfiguredError("Vector database not configured.")

    async def collection_exists(self, name: str) -> bool:
        raise VectorDBNotConfiguredError("Vector database not configured.")

    async def get_collection_stats(self, name: str) -> Dict[str, Any]:
        raise VectorDBNotConfiguredError("Vector database not configured.")


def create_collection_manager(
    enabled: bool = False,
    **kwargs: Any
) -> VectorCollectionManager:
    """
    Factory function to create vector collection manager.

    Args:
        enabled: Must be True to create a real manager (not implemented).
        **kwargs: Configuration for future vector DB client.

    Returns:
        VectorCollectionManager instance (NoOpVectorCollectionManager if disabled).

    Raises:
        ValueError: If enabled=True (no implementation exists).
    """
    if enabled:
        raise ValueError(
            "Vector collection manager not implemented. "
            "Current architecture uses PostgreSQL FTS. "
            "Set enabled=False or implement VectorCollectionManager for your vector DB."
        )
    return NoOpVectorCollectionManager()


__all__ = [
    "VectorDBNotConfiguredError",
    "DistanceMetric",
    "CollectionConfig",
    "CollectionInfo",
    "VectorCollectionManager",
    "NoOpVectorCollectionManager",
    "create_collection_manager",
]
