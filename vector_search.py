"""
Vector Search Tool for Mahila Udyam AI Engine.

Provides a controlled vector-search abstraction ONLY if the final architecture
explicitly requires vector search.

CURRENT ARCHITECTURE DECISION:
------------------------------
The project uses PostgreSQL Full-Text Search as the primary retrieval mechanism.
Vector search is NOT currently required.

DO NOT automatically introduce:
- Pinecone
- Chroma
- FAISS
- Weaviate
- Another vector database

This module provides a clean interface/placeholder. It does NOT:
- Implement fake functionality
- Introduce an unnecessary vector database dependency
- Allow AI agents to directly access PostgreSQL

If the architecture changes to require vector search (e.g., hybrid search with
semantic similarity), implement the approved provider here with proper configuration.
"""

import os
import logging
from typing import Optional
from dataclasses import dataclass
from pathlib import Path
from abc import ABC, abstractmethod

from dotenv import load_dotenv

# Load .env from project root
project_root = Path(__file__).resolve().parents[2]
dotenv_path = project_root / ".env" / ".env_example"
load_dotenv(dotenv_path=dotenv_path)

logger = logging.getLogger(__name__)


def _get_env(key: str, default: str | None = None) -> str | None:
    """Get environment variable with optional default."""
    value = os.getenv(key, default)
    return value.strip() if value else None


@dataclass
class VectorSearchResult:
    """Result from vector search."""
    document_id: str
    content: str
    score: float
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class VectorSearchQuery:
    """Query for vector search."""
    query_vector: list[float]
    top_k: int = 10
    filter_metadata: dict = None
    business_id: str = None

    def __post_init__(self):
        if self.filter_metadata is None:
            self.filter_metadata = {}


class VectorSearchProvider(ABC):
    """Abstract base class for vector search providers."""

    @abstractmethod
    async def upsert(
        self,
        vectors: list[list[float]],
        documents: list[str],
        ids: list[str],
        metadata: list[dict] = None,
    ) -> list[str]:
        """Insert or update vectors in the index."""
        pass

    @abstractmethod
    async def search(self, query: VectorSearchQuery) -> list[VectorSearchResult]:
        """Search for similar vectors."""
        pass

    @abstractmethod
    async def delete(self, ids: list[str]) -> bool:
        """Delete vectors by IDs."""
        pass

    @abstractmethod
    async def get_stats(self) -> dict:
        """Get index statistics."""
        pass


class VectorSearchToolError(Exception):
    """Base exception for vector search tool errors."""
    pass


class VectorSearchNotConfiguredError(VectorSearchToolError):
    """Raised when vector search is not configured/required."""
    pass


class VectorSearchClient:
    """
    Client for vector search operations.

    CURRENT STATUS: Not configured - using PostgreSQL Full-Text Search instead.

    Usage (when implemented):
        client = VectorSearchClient()
        await client.upsert(vectors, documents, ids, metadata)
        results = await client.search(query_vector, top_k=5)
    """

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        index_name: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 3,
    ):
        """
        Initialize Vector Search client.

        Args:
            provider: Vector search provider (e.g., "pinecone", "chroma", "weaviate", "pgvector")
            api_key: Provider API key
            base_url: Provider base URL (for self-hosted)
            index_name: Index/collection name
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts

        Note:
            Currently raises VectorSearchNotConfiguredError because the project
            uses PostgreSQL Full-Text Search, not vector search.
        """
        self.provider = provider or _get_env("VECTOR_SEARCH_PROVIDER")
        self.api_key = api_key or _get_env("VECTOR_SEARCH_API_KEY")
        self.base_url = (base_url or _get_env("VECTOR_SEARCH_BASE_URL", "")).rstrip("/")
        self.index_name = index_name or _get_env("VECTOR_SEARCH_INDEX", "mahila-udyam")
        self.timeout = timeout
        self.max_retries = max_retries

        if not self.provider:
            logger.warning(
                "VectorSearchClient initialized but VECTOR_SEARCH_PROVIDER not set. "
                "Project currently uses PostgreSQL Full-Text Search. "
                "Vector search is not required unless architecture changes to hybrid/vector search."
            )

    async def upsert(
        self,
        vectors: list[list[float]],
        documents: list[str],
        ids: list[str],
        metadata: list[dict] = None,
    ) -> list[str]:
        """
        Insert or update vectors in the index.

        Raises:
            VectorSearchNotConfiguredError: Vector search not configured for current architecture
        """
        raise VectorSearchNotConfiguredError(
            "Vector search not configured. Current architecture uses PostgreSQL Full-Text Search. "
            "Set VECTOR_SEARCH_PROVIDER environment variable if vector search is required."
        )

    async def search(
        self,
        query_vector: list[float],
        top_k: int = 10,
        filter_metadata: Optional[dict] = None,
        business_id: Optional[str] = None,
    ) -> list[VectorSearchResult]:
        """
        Search for similar vectors.

        Raises:
            VectorSearchNotConfiguredError: Vector search not configured for current architecture
        """
        raise VectorSearchNotConfiguredError(
            "Vector search not configured. Current architecture uses PostgreSQL Full-Text Search. "
            "Set VECTOR_SEARCH_PROVIDER environment variable if vector search is required."
        )

    async def delete(self, ids: list[str]) -> bool:
        """
        Delete vectors by IDs.

        Raises:
            VectorSearchNotConfiguredError: Vector search not configured for current architecture
        """
        raise VectorSearchNotConfiguredError(
            "Vector search not configured. Current architecture uses PostgreSQL Full-Text Search."
        )

    async def get_stats(self) -> dict:
        """
        Get index statistics.

        Raises:
            VectorSearchNotConfiguredError: Vector search not configured for current architecture
        """
        raise VectorSearchNotConfiguredError(
            "Vector search not configured. Current architecture uses PostgreSQL Full-Text Search."
        )

    async def __aenter__(self) -> "VectorSearchClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


# Convenience functions
async def upsert_vectors(
    vectors: list[list[float]],
    documents: list[str],
    ids: list[str],
    metadata: list[dict] = None,
) -> list[str]:
    """Upsert vectors (not configured - uses PostgreSQL FTS)."""
    async with VectorSearchClient() as client:
        return await client.upsert(vectors, documents, ids, metadata)


async def search_vectors(
    query_vector: list[float],
    top_k: int = 10,
    filter_metadata: Optional[dict] = None,
    business_id: Optional[str] = None,
) -> list[VectorSearchResult]:
    """Search vectors (not configured - uses PostgreSQL FTS)."""
    async with VectorSearchClient() as client:
        return await client.search(query_vector, top_k, filter_metadata, business_id)


async def delete_vectors(ids: list[str]) -> bool:
    """Delete vectors (not configured - uses PostgreSQL FTS)."""
    async with VectorSearchClient() as client:
        return await client.delete(ids)


# Future implementation guide:
#
# When vector search is explicitly required (e.g., hybrid search with semantic similarity):
#
# 1. Set environment variables for the APPROVED provider:
#    VECTOR_SEARCH_PROVIDER=pinecone|chroma|weaviate|pgvector
#    VECTOR_SEARCH_API_KEY=...
#    VECTOR_SEARCH_BASE_URL=... (for self-hosted)
#    VECTOR_SEARCH_INDEX=mahila-udyam
#
# 2. Implement concrete provider class:
#
# class PineconeProvider(VectorSearchProvider):
#     def __init__(self, api_key: str, index_name: str, ...):
#         import pinecone
#         self.index = pinecone.Index(index_name)
#     
#     async def upsert(self, vectors, documents, ids, metadata):
#         # Upsert to Pinecone
#         ...
#     
#     async def search(self, query: VectorSearchQuery) -> list[VectorSearchResult]:
#         # Query Pinecone
#         ...
#     
#     async def delete(self, ids: list[str]) -> bool:
#         # Delete from Pinecone
#         ...
#     
#     async def get_stats(self) -> dict:
#         # Return index stats
#         ...
#
# 3. Update VectorSearchClient to instantiate the approved provider based on VECTOR_SEARCH_PROVIDER
#
# IMPORTANT: Only implement the provider that has been explicitly approved.
# Do not add support for multiple providers "just in case".