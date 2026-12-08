"""
Search interface for RAG.

Thin wrapper over retrieval.py providing:
- Query normalization
- Error handling (backend errors, timeouts, no results)
- Structured response formatting

Does NOT implement retrieval - delegates to retrieval.Retriever.
"""

import logging
import asyncio
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from .retrieval import (
    Retriever,
    SearchResult,
    SearchResponse,
    MissingBackendContractError,
    create_retriever,
)

logger = logging.getLogger(__name__)


class SearchStatus(str, Enum):
    """Status of search operation."""
    SUCCESS = "success"
    NO_RESULTS = "no_results"
    BACKEND_ERROR = "backend_error"
    TIMEOUT = "timeout"
    INVALID_QUERY = "invalid_query"
    BACKEND_UNAVAILABLE = "backend_unavailable"


@dataclass
class SearchError:
    """Error information for failed searches."""
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


@dataclass
class SearchOutput:
    """Structured search output."""
    query: str
    normalized_query: str
    status: SearchStatus
    results: List[SearchResult] = field(default_factory=list)
    total_results: int = 0
    error: Optional[SearchError] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class QueryNormalizer:
    """Normalize search queries for better retrieval."""

    def __init__(
        self,
        lowercase: bool = True,
        strip_punctuation: bool = False,
        expand_abbreviations: bool = False,
        max_length: int = 500,
    ):
        self.lowercase = lowercase
        self.strip_punctuation = strip_punctuation
        self.expand_abbreviations = expand_abbreviations
        self.max_length = max_length

        self._abbreviations = {
            "gst": "goods and services tax",
            "pan": "permanent account number",
            "tan": "tax deduction account number",
            "cin": "corporate identity number",
            "din": "director identification number",
            "msme": "micro small medium enterprises",
            "udyam": "udyam registration",
            "invoice": "invoice bill receipt",
            "po": "purchase order",
            "grn": "goods receipt note",
        }

    def normalize(self, query: str) -> str:
        """Normalize a search query."""
        if not query or not query.strip():
            return ""

        normalized = query.strip()

        if len(normalized) > self.max_length:
            normalized = normalized[:self.max_length]
            logger.warning(f"Query truncated to {self.max_length} chars")

        if self.lowercase:
            normalized = normalized.lower()

        if self.expand_abbreviations:
            words = normalized.split()
            expanded = []
            for word in words:
                expanded.append(self._abbreviations.get(word, word))
            normalized = " ".join(expanded)

        if self.strip_punctuation:
            import re
            normalized = re.sub(r"[^\w\s]", " ", normalized)
            normalized = re.sub(r"\s+", " ", normalized).strip()

        return normalized


class SearchService:
    """
    High-level search service using retrieval.Retriever.
    
    Handles:
    - Query normalization
    - Timeout handling
    - Backend error handling
    - No results handling
    - Structured response formatting
    """

    def __init__(
        self,
        retriever: Optional[Retriever] = None,
        normalizer: Optional[QueryNormalizer] = None,
        default_limit: int = 10,
        timeout_seconds: float = 30.0,
    ):
        """
        Initialize search service.
        
        Args:
            retriever: Retriever instance (creates default if None).
            normalizer: QueryNormalizer instance (creates default if None).
            default_limit: Default result limit.
            timeout_seconds: Search timeout in seconds.
        """
        self.retriever = retriever or create_retriever(allow_noop=True)
        self.normalizer = normalizer or QueryNormalizer()
        self.default_limit = default_limit
        self.timeout_seconds = timeout_seconds

    async def search(
        self,
        query: str,
        limit: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
        normalize: bool = True,
        **kwargs
    ) -> SearchOutput:
        """
        Perform a knowledge search.
        
        Args:
            query: User query string.
            limit: Maximum results (default: self.default_limit).
            filters: Optional metadata filters.
            normalize: Whether to normalize query.
            **kwargs: Additional parameters passed to retriever.
        
        Returns:
            SearchOutput with results and status.
        """
        if not query or not query.strip():
            return SearchOutput(
                query=query,
                normalized_query="",
                status=SearchStatus.INVALID_QUERY,
                error=SearchError(
                    code="EMPTY_QUERY",
                    message="Query cannot be empty",
                ),
            )

        normalized = self.normalizer.normalize(query) if normalize else query.strip()
        limit = limit or self.default_limit

        try:
            response = await asyncio.wait_for(
                self.retriever.retrieve(
                    query=normalized,
                    limit=limit,
                    filters=filters,
                    **kwargs
                ),
                timeout=self.timeout_seconds,
            )

            if not response.results:
                return SearchOutput(
                    query=query,
                    normalized_query=normalized,
                    status=SearchStatus.NO_RESULTS,
                    results=[],
                    total_results=0,
                    metadata={"search_metadata": response.search_metadata},
                )

            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.SUCCESS,
                results=response.results,
                total_results=response.total_results,
                metadata={"search_metadata": response.search_metadata},
            )

        except asyncio.TimeoutError:
            logger.error(f"Search timeout for query: {query[:100]}")
            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.TIMEOUT,
                error=SearchError(
                    code="SEARCH_TIMEOUT",
                    message=f"Search timed out after {self.timeout_seconds}s",
                    details={"timeout_seconds": self.timeout_seconds},
                ),
            )

        except MissingBackendContractError as e:
            logger.error(f"Backend contract missing: {e}")
            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.BACKEND_UNAVAILABLE,
                error=SearchError(
                    code="BACKEND_CONTRACT_MISSING",
                    message=str(e),
                ),
            )

        except Exception as e:
            logger.exception(f"Search backend error for query: {query[:100]}")
            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.BACKEND_ERROR,
                error=SearchError(
                    code="BACKEND_ERROR",
                    message=f"Backend search failed: {type(e).__name__}",
                    details={"error_type": type(e).__name__, "error_message": str(e)},
                ),
            )

    async def search_with_context(
        self,
        query: str,
        context: Dict[str, Any],
        limit: Optional[int] = None,
        normalize: bool = True,
    ) -> SearchOutput:
        """
        Search with additional context (user, session, history).
        
        Args:
            query: User query string.
            context: Context dict (user_id, session_id, conversation_history, etc.).
            limit: Maximum results.
            normalize: Whether to normalize query.
        
        Returns:
            SearchOutput with results and status.
        """
        if not query or not query.strip():
            return SearchOutput(
                query=query,
                normalized_query="",
                status=SearchStatus.INVALID_QUERY,
                error=SearchError(code="EMPTY_QUERY", message="Query cannot be empty"),
            )

        normalized = self.normalizer.normalize(query) if normalize else query.strip()
        limit = limit or self.default_limit

        try:
            response = await asyncio.wait_for(
                self.retriever.retrieve_with_context(
                    query=normalized,
                    context=context,
                    limit=limit,
                ),
                timeout=self.timeout_seconds,
            )

            if not response.results:
                return SearchOutput(
                    query=query,
                    normalized_query=normalized,
                    status=SearchStatus.NO_RESULTS,
                    results=[],
                    total_results=0,
                    metadata={"search_metadata": response.search_metadata},
                )

            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.SUCCESS,
                results=response.results,
                total_results=response.total_results,
                metadata={"search_metadata": response.search_metadata},
            )

        except asyncio.TimeoutError:
            logger.error(f"Context search timeout for query: {query[:100]}")
            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.TIMEOUT,
                error=SearchError(
                    code="SEARCH_TIMEOUT",
                    message=f"Search timed out after {self.timeout_seconds}s",
                ),
            )

        except MissingBackendContractError as e:
            logger.error(f"Backend contract missing: {e}")
            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.BACKEND_UNAVAILABLE,
                error=SearchError(code="BACKEND_CONTRACT_MISSING", message=str(e)),
            )

        except Exception as e:
            logger.exception(f"Context search backend error: {query[:100]}")
            return SearchOutput(
                query=query,
                normalized_query=normalized,
                status=SearchStatus.BACKEND_ERROR,
                error=SearchError(
                    code="BACKEND_ERROR",
                    message=f"Backend search failed: {type(e).__name__}",
                    details={"error_type": type(e).__name__},
                ),
            )


def create_search_service(
    retriever: Optional[Retriever] = None,
    normalizer: Optional[QueryNormalizer] = None,
    default_limit: int = 10,
    timeout_seconds: float = 30.0,
) -> SearchService:
    """
    Factory function to create SearchService.
    
    Args:
        retriever: Retriever instance (uses retrieval.create_retriever if None).
        normalizer: QueryNormalizer instance (creates default if None).
        default_limit: Default result limit.
        timeout_seconds: Search timeout in seconds.
    
    Returns:
        Configured SearchService instance.
    """
    return SearchService(
        retriever=retriever,
        normalizer=normalizer,
        default_limit=default_limit,
        timeout_seconds=timeout_seconds,
    )


def sync_search(
    query: str,
    service: Optional[SearchService] = None,
    **kwargs
) -> SearchOutput:
    """
    Synchronous wrapper for search().
    
    Note: Creates new event loop. For repeated searches, use async directly.
    
    Args:
        query: Search query.
        service: Optional SearchService instance.
        **kwargs: Passed to search().
    
    Returns:
        SearchOutput.
    """
    if service is None:
        service = create_search_service()
    return asyncio.run(service.search(query, **kwargs))


__all__ = [
    "SearchStatus",
    "SearchError",
    "SearchOutput",
    "QueryNormalizer",
    "SearchService",
    "create_search_service",
    "sync_search",
]