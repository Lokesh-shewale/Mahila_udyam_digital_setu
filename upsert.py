"""
Vector Database Upsert Operations Abstraction.

CURRENT ARCHITECTURE: PostgreSQL Full-Text Search (FTS)

This project uses PostgreSQL FTS as the primary retrieval mechanism for RAG.
Vector database upsert operations are NOT currently used.

This module exists to:
1. Document the architectural decision
2. Provide a clean abstraction for vector upsert if vector search is needed in the future
3. Prevent accidental introduction of vector DB upsert logic

DO NOT:
- Implement fake upsert operations
- Add batch upsert logic for Pinecone, Chroma, FAISS, Weaviate, etc.
- Connect directly to PostgreSQL from this module

The retrieval flow is:
User Question → AI Retrieval → Backend Knowledge Search API → PostgreSQL FTS → Results

Document ingestion flow (if needed):
Documents → Backend Ingestion API → PostgreSQL FTS

See rag/retrieval.py for the retrieval abstraction.
See rag/ingestion.py for document ingestion.
See vector_db/client.py for the client abstraction.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod


class VectorDBNotConfiguredError(RuntimeError):
    """Raised when vector database operations are attempted but not configured."""
    pass


@dataclass
class UpsertRequest:
    """Request structure for vector upsert (future use)."""
    vectors: List[List[float]]
    payloads: List[Dict[str, Any]]
    ids: Optional[List[str]] = None
    namespace: Optional[str] = None


@dataclass
class UpsertResponse:
    """Response structure for vector upsert (future use)."""
    upserted_count: int
    failed_count: int
    errors: List[Dict[str, Any]]
    operation_id: Optional[str] = None


class VectorUpserter(ABC):
    """
    Abstract vector upserter.

    NOT IMPLEMENTED - PostgreSQL FTS is used instead.

    If vector upsert becomes necessary, implement this interface
    for batch vector insertion/updates.
    """

    @abstractmethod
    async def upsert(self, request: UpsertRequest) -> UpsertResponse:
        """
        Upsert vectors with payloads.

        NOT IMPLEMENTED - Use PostgreSQL FTS via backend ingestion API.
        """
        raise VectorDBNotConfiguredError(
            "Vector database upsert not configured. "
            "This project uses PostgreSQL FTS for retrieval. "
            "Document ingestion is handled via backend API. "
            "See rag/ingestion.py for document processing."
        )

    @abstractmethod
    async def upsert_batch(
        self,
        requests: List[UpsertRequest],
        batch_size: int = 100,
    ) -> List[UpsertResponse]:
        """Batch upsert multiple requests. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database upsert not configured.")

    @abstractmethod
    async def wait_for_indexing(self, operation_id: str, timeout_seconds: float = 60.0) -> bool:
        """Wait for async indexing to complete. NOT IMPLEMENTED."""
        raise VectorDBNotConfiguredError("Vector database upsert not configured.")


class NoOpVectorUpserter(VectorUpserter):
    """
    No-op vector upserter that raises clear errors.

    Use this when vector DB upsert is not needed (current architecture).
    """

    async def upsert(self, request: UpsertRequest) -> UpsertResponse:
        raise VectorDBNotConfiguredError(
            "Vector database upsert not configured. "
            "Current architecture uses PostgreSQL FTS via backend API. "
            "Document ingestion is handled via backend ingestion endpoints. "
            "Do not add vector DB dependencies without architectural review."
        )

    async def upsert_batch(
        self,
        requests: List[UpsertRequest],
        batch_size: int = 100,
    ) -> List[UpsertResponse]:
        raise VectorDBNotConfiguredError("Vector database upsert not configured.")

    async def wait_for_indexing(self, operation_id: str, timeout_seconds: float = 60.0) -> bool:
        raise VectorDBNotConfiguredError("Vector database upsert not configured.")


def create_vector_upserter(
    enabled: bool = False,
    **kwargs: Any
) -> VectorUpserter:
    """
    Factory function to create vector upserter.

    Args:
        enabled: Must be True to create a real upserter (not implemented).
        **kwargs: Configuration for future vector DB client.

    Returns:
        VectorUpserter instance (NoOpVectorUpserter if disabled).

    Raises:
        ValueError: If enabled=True (no implementation exists).
    """
    if enabled:
        raise ValueError(
            "Vector upserter not implemented. "
            "Current architecture uses PostgreSQL FTS. "
            "Set enabled=False or implement VectorUpserter for your vector DB."
        )
    return NoOpVectorUpserter()


__all__ = [
    "VectorDBNotConfiguredError",
    "UpsertRequest",
    "UpsertResponse",
    "VectorUpserter",
    "NoOpVectorUpserter",
    "create_vector_upserter",
]