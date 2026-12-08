"""
Knowledge retrieval for RAG.

PREFERRED ARCHITECTURE:
User Question → AI Retrieval → Backend Knowledge Search API → PostgreSQL FTS → Results

CRITICAL: AI MUST NOT connect directly to PostgreSQL.
Use backend APIs only. Do not invent endpoints.

MISSING BACKEND CONTRACT:
Knowledge/RAG search endpoint required.
Confirm /api/v1/rag/search or equivalent exists in backend OpenAPI/spec.
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """A single search result from knowledge base."""
    content: str
    source: str
    metadata: Dict[str, Any]
    score: Optional[float] = None
    rank: Optional[int] = None


@dataclass
class SearchResponse:
    """Response from knowledge search."""
    query: str
    results: List[SearchResult]
    total_results: int
    search_metadata: Dict[str, Any]


class BackendSearchClient(ABC):
    """
    Abstract backend search client.
    
    Implement this to match your actual backend API contract.
    Do not instantiate directly - provide a concrete implementation.
    """

    @abstractmethod
    async def search(
        self,
        query: str,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> SearchResponse:
        """
        Search knowledge base via backend API.
        
        Args:
            query: Search query text.
            limit: Maximum number of results.
            filters: Optional metadata filters (tags, categories, etc.).
            **kwargs: Additional backend-specific parameters.
        
        Returns:
            SearchResponse with results.
        
        Raises:
            NotImplementedError: If backend endpoint not implemented.
        """
        pass

    @abstractmethod
    async def search_with_context(
        self,
        query: str,
        context: Dict[str, Any],
        limit: int = 10,
    ) -> SearchResponse:
        """
        Search with additional context (user, session, conversation history).
        
        Args:
            query: Search query text.
            context: Context dict (user_id, session_id, conversation_history, etc.).
            limit: Maximum number of results.
        
        Returns:
            SearchResponse with results.
        """
        pass


class MissingBackendContractError(RuntimeError):
    """Raised when required backend search endpoint is not available."""
    pass


class Retriever:
    """
    Knowledge retriever using backend search API.
    
    Does NOT connect to PostgreSQL directly.
    Requires a BackendSearchClient implementation.
    """

    def __init__(
        self,
        backend_client: Optional[BackendSearchClient] = None,
        default_limit: int = 10,
    ):
        """
        Initialize retriever.
        
        Args:
            backend_client: BackendSearchClient implementation.
                           If None, raises MissingBackendContractError on search.
            default_limit: Default result limit.
        """
        self.backend_client = backend_client
        self.default_limit = default_limit

    def _require_backend(self) -> BackendSearchClient:
        """Get backend client or raise if not configured."""
        if self.backend_client is None:
            raise MissingBackendContractError(
                "MISSING BACKEND CONTRACT: Knowledge/RAG search endpoint required. "
                "Provide a BackendSearchClient implementation that calls your "
                "backend search API (e.g., /api/v1/rag/search). "
                "Do not invent endpoints - confirm from backend OpenAPI/spec."
            )
        return self.backend_client

    async def retrieve(
        self,
        query: str,
        limit: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> SearchResponse:
        """
        Retrieve knowledge relevant to query.
        
        Args:
            query: User question or search query.
            limit: Maximum results (default: self.default_limit).
            filters: Optional metadata filters.
            **kwargs: Passed to backend search.
        
        Returns:
            SearchResponse with content, source, metadata, relevance.
        
        Raises:
            MissingBackendContractError: If no backend client configured.
        """
        client = self._require_backend()
        limit = limit or self.default_limit
        
        logger.info(f"Retrieving knowledge for query: {query[:100]}...")
        
        return await client.search(
            query=query,
            limit=limit,
            filters=filters,
            **kwargs
        )

    async def retrieve_with_context(
        self,
        query: str,
        context: Dict[str, Any],
        limit: Optional[int] = None,
    ) -> SearchResponse:
        """
        Retrieve knowledge with additional context.
        
        Args:
            query: User question.
            context: Dict with user_id, session_id, conversation_history, etc.
            limit: Maximum results.
        
        Returns:
            SearchResponse with results.
        
        Raises:
            MissingBackendContractError: If no backend client configured.
        """
        client = self._require_backend()
        limit = limit or self.default_limit
        
        logger.info(f"Retrieving with context for query: {query[:100]}...")
        
        return await client.search_with_context(
            query=query,
            context=context,
            limit=limit,
        )


class NoOpRetriever(Retriever):
    """
    Retriever that returns empty results when no backend is available.
    
    Use for testing or when RAG is disabled.
    """

    def __init__(self):
        super().__init__(backend_client=None, default_limit=0)

    def _require_backend(self) -> BackendSearchClient:
        return _NoOpBackendClient()


class _NoOpBackendClient(BackendSearchClient):
    """No-op backend client that returns empty results."""

    async def search(
        self,
        query: str,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> SearchResponse:
        logger.warning("NoOpRetriever: returning empty results (no backend configured)")
        return SearchResponse(
            query=query,
            results=[],
            total_results=0,
            search_metadata={"backend": "noop", "warning": "No backend search client configured"},
        )

    async def search_with_context(
        self,
        query: str,
        context: Dict[str, Any],
        limit: int = 10,
    ) -> SearchResponse:
        return await self.search(query, limit)


def create_retriever(
    backend_client: Optional[BackendSearchClient] = None,
    default_limit: int = 10,
    allow_noop: bool = False,
) -> Retriever:
    """
    Factory function to create retriever.
    
    Args:
        backend_client: BackendSearchClient implementation.
        default_limit: Default result limit.
        allow_noop: If True, returns NoOpRetriever when backend_client is None.
    
    Returns:
        Retriever instance.
    
    Raises:
        ValueError: If backend_client is None and allow_noop is False.
    """
    if backend_client is None:
        if allow_noop:
            return NoOpRetriever()
        raise ValueError(
            "backend_client is required. "
            "Implement BackendSearchClient to call your backend search API. "
            "Set allow_noop=True only for testing/disabled RAG."
        )
    return Retriever(backend_client=backend_client, default_limit=default_limit)


__all__ = [
    "SearchResult",
    "SearchResponse",
    "BackendSearchClient",
    "MissingBackendContractError",
    "Retriever",
    "NoOpRetriever",
    "create_retriever",
]