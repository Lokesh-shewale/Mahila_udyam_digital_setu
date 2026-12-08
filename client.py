"""
Vector Database Client Abstraction.

CURRENT ARCHITECTURE: PostgreSQL Full-Text Search (FTS)

This project uses PostgreSQL FTS as the primary retrieval mechanism for RAG.
Vector databases (Pinecone, Chroma, FAISS, Weaviate, etc.) are NOT currently used.

This module exists to:
1. Document the architectural decision
2. Provide a clean abstraction if vector search is needed in the future
3. Prevent accidental introduction of vector DB dependencies

DO NOT:
- Add Pinecone, Chroma, FAISS, Weaviate, or other vector DB clients here
- Implement vector search logic
- Connect directly to PostgreSQL from this module

The retrieval flow is:
User Question → AI Retrieval → Backend Knowledge Search API → PostgreSQL FTS → Results

See rag/retrieval.py for the retrieval abstraction.
See rag/search.py for the search service.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod


class VectorDBNotConfiguredError(RuntimeError):
    """Raised when vector database operations are attempted but not configured."""
    pass


@dataclass
class VectorSearchResult:
    """Placeholder for future vector search result structure."""
    content: str
    source: str
    metadata: Dict[str, Any]
    score: float
    vector: Optional[List[float]] = None


@dataclass
class VectorSearchResponse:
    """Placeholder for future vector search response structure."""
    query: str
    results: List[VectorSearchResult]
    total_results: int
    search_metadata: Dict[str, Any]


class VectorDBClient(ABC):
    """
    Abstract vector database client.

    NOT IMPLEMENTED - PostgreSQL FTS is used instead.

    If vector search becomes necessary, implement this interface
    and update the retrieval architecture accordingly.
    """

    @abstractmethod
    async def upsert(
        self,
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> bool:
        """
        Upsert vectors with payloads.

        NOT IMPLEMENTED - Use PostgreSQL FTS via backend API.
        """
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "This project uses PostgreSQL FTS for retrieval. "
            "See rag/retrieval.py for the search abstraction."
        )

    @abstractmethod
    async def search(
        self,
        query_vector: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> VectorSearchResponse:
        """
        Search for similar vectors.

        NOT IMPLEMENTED - Use PostgreSQL FTS via backend API.
        """
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "This project uses PostgreSQL FTS for retrieval. "
            "See rag/retrieval.py for the search abstraction."
        )

    @abstractmethod
    async def delete(self, ids: List[str]) -> bool:
        """Delete vectors by ID. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")

    @abstractmethod
    async def health_check(self) -> bool:
        """Check vector DB health. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database not configured.")


class NoOpVectorDBClient(VectorDBClient):
    """
    No-op vector DB client that raises clear errors.

    Use this when vector DB is not needed (current architecture).
    """

    async def upsert(
        self,
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> bool:
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "Current architecture uses PostgreSQL FTS via backend API. "
            "Do not add vector DB dependencies without architectural review."
        )

    async def search(
        self,
        query_vector: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> VectorSearchResponse:
        raise VectorDBNotConfiguredError(
            "Vector database not configured. "
            "Current architecture uses PostgreSQL FTS via backend API. "
            "Use rag.retrieval.Retriever for knowledge search."
        )

    async def delete(self, ids: List[str]) -> bool:
        raise VectorDBNotConfiguredError("Vector database not configured.")

    async def health_check(self) -> bool:
        return False


def create_vector_db_client(
    enabled: bool = False,
    **kwargs: Any
) -> VectorDBClient:
    """
    Factory function to create vector DB client.

    Args:
        enabled: Must be True to create a real client (not implemented).
        **kwargs: Configuration for future vector DB client.

    Returns:
        VectorDBClient instance (NoOpVectorDBClient if disabled).

    Raises:
        ValueError: If enabled=True (no implementation exists).
    """
    if enabled:
        raise ValueError(
            "Vector database client not implemented. "
            "Current architecture uses PostgreSQL FTS. "
            "Set enabled=False or implement VectorDBClient for your vector DB."
        )
    return NoOpVectorDBClient()


__all__ = [
    "VectorDBNotConfiguredError",
    "VectorSearchResult",
    "VectorSearchResponse",
    "VectorDBClient",
    "NoOpVectorDBClient",
    "create_vector_db_client",
]