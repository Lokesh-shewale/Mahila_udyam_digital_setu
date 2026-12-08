"""
Reranking for RAG retrieved results.

Simple, deterministic reranking using available signals:
- Backend-provided score/rank
- Query term overlap (TF-IDF style)
- Source relevance preferences
- Metadata matching

No external models, no LLM calls, no database access.
"""

import logging
import re
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field
from enum import Enum

from .retrieval import SearchResult, SearchResponse

logger = logging.getLogger(__name__)


class RerankStrategy(str, Enum):
    """Available reranking strategies."""
    BACKEND_SCORE = "backend_score"
    TERM_OVERLAP = "term_overlap"
    SOURCE_PRIORITY = "source_priority"
    METADATA_MATCH = "metadata_match"
    COMBINED = "combined"


@dataclass
class RerankWeights:
    """Weights for combined reranking strategy."""
    backend_score: float = 0.4
    term_overlap: float = 0.3
    source_priority: float = 0.2
    metadata_match: float = 0.1

    def normalize(self) -> "RerankWeights":
        """Return normalized weights summing to 1.0."""
        total = (self.backend_score + self.term_overlap + 
                 self.source_priority + self.metadata_match)
        if total == 0:
            return RerankWeights()
        return RerankWeights(
            backend_score=self.backend_score / total,
            term_overlap=self.term_overlap / total,
            source_priority=self.source_priority / total,
            metadata_match=self.metadata_match / total,
        )


@dataclass
class RerankConfig:
    """Configuration for reranker."""
    strategy: RerankStrategy = RerankStrategy.COMBINED
    weights: RerankWeights = field(default_factory=RerankWeights)
    source_priority: Dict[str, float] = field(default_factory=dict)
    metadata_boosts: Dict[str, Dict[Any, float]] = field(default_factory=dict)
    min_score_threshold: float = 0.0
    preserve_original_order_ties: bool = True


def _tokenize(text: str) -> Set[str]:
    """Simple tokenization for term overlap calculation."""
    if not text:
        return set()
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    tokens = text.split()
    return {t for t in tokens if len(t) > 2}


def _term_overlap_score(query: str, content: str) -> float:
    """Calculate Jaccard-like term overlap score between query and content."""
    query_terms = _tokenize(query)
    content_terms = _tokenize(content)

    if not query_terms or not content_terms:
        return 0.0

    intersection = query_terms & content_terms
    union = query_terms | content_terms

    return len(intersection) / len(union) if union else 0.0


def _backend_score(result: SearchResult) -> float:
    """Extract and normalize backend-provided score."""
    if result.score is not None:
        return max(0.0, min(1.0, result.score))
    if result.rank is not None and result.rank > 0:
        return 1.0 / result.rank
    return 0.5


def _source_priority_score(result: SearchResult, priority_map: Dict[str, float]) -> float:
    """Score based on source priority configuration."""
    return priority_map.get(result.source, 0.5)


def _metadata_match_score(result: SearchResult, boosts: Dict[str, Dict[Any, float]]) -> float:
    """Score based on metadata field matches."""
    if not boosts:
        return 0.5

    total_boost = 0.0
    matched_fields = 0

    for field, value_boosts in boosts.items():
        if field in result.metadata:
            metadata_value = result.metadata[field]
            if metadata_value in value_boosts:
                total_boost += value_boosts[metadata_value]
                matched_fields += 1

    if matched_fields == 0:
        return 0.5

    return min(1.0, total_boost / matched_fields)


@dataclass
class RerankedResult:
    """Result with reranking score and details."""
    result: SearchResult
    rerank_score: float
    component_scores: Dict[str, float]
    original_index: int


class Reranker:
    """
    Deterministic reranker for search results.

    Uses configurable strategies to reorder results based on:
    - Backend-provided relevance scores
    - Query term overlap with content
    - Source priority preferences
    - Metadata field matches
    """

    def __init__(self, config: Optional[RerankConfig] = None):
        """
        Initialize reranker.

        Args:
            config: RerankConfig with strategy, weights, and preferences.
        """
        self.config = config or RerankConfig()
        self.config.weights = self.config.weights.normalize()

    def rerank(
        self,
        query: str,
        results: List[SearchResult],
        top_k: Optional[int] = None,
    ) -> List[SearchResult]:
        """
        Rerank search results.

        Args:
            query: Original search query.
            results: List of SearchResult to rerank.
            top_k: Return only top K results (None for all).

        Returns:
            Reranked list of SearchResult.
        """
        if not results:
            return []

        query_terms = _tokenize(query)
        if not query_terms:
            logger.warning("Empty query after tokenization, returning original order")
            return results[:top_k] if top_k else results

        reranked = []
        for idx, result in enumerate(results):
            component_scores = {}

            if self.config.strategy in (RerankStrategy.BACKEND_SCORE, RerankStrategy.COMBINED):
                component_scores["backend_score"] = _backend_score(result)

            if self.config.strategy in (RerankStrategy.TERM_OVERLAP, RerankStrategy.COMBINED):
                component_scores["term_overlap"] = _term_overlap_score(query, result.content)

            if self.config.strategy in (RerankStrategy.SOURCE_PRIORITY, RerankStrategy.COMBINED):
                component_scores["source_priority"] = _source_priority_score(
                    result, self.config.source_priority
                )

            if self.config.strategy in (RerankStrategy.METADATA_MATCH, RerankStrategy.COMBINED):
                component_scores["metadata_match"] = _metadata_match_score(
                    result, self.config.metadata_boosts
                )

            if self.config.strategy == RerankStrategy.COMBINED:
                w = self.config.weights
                rerank_score = (
                    w.backend_score * component_scores.get("backend_score", 0.5) +
                    w.term_overlap * component_scores.get("term_overlap", 0.5) +
                    w.source_priority * component_scores.get("source_priority", 0.5) +
                    w.metadata_match * component_scores.get("metadata_match", 0.5)
                )
            elif self.config.strategy == RerankStrategy.BACKEND_SCORE:
                rerank_score = component_scores.get("backend_score", 0.5)
            elif self.config.strategy == RerankStrategy.TERM_OVERLAP:
                rerank_score = component_scores.get("term_overlap", 0.0)
            elif self.config.strategy == RerankStrategy.SOURCE_PRIORITY:
                rerank_score = component_scores.get("source_priority", 0.5)
            elif self.config.strategy == RerankStrategy.METADATA_MATCH:
                rerank_score = component_scores.get("metadata_match", 0.5)
            else:
                rerank_score = 0.5

            if rerank_score < self.config.min_score_threshold:
                continue

            reranked.append(RerankedResult(
                result=result,
                rerank_score=rerank_score,
                component_scores=component_scores,
                original_index=idx,
            ))

        if self.config.preserve_original_order_ties:
            reranked.sort(key=lambda r: (-r.rerank_score, r.original_index))
        else:
            reranked.sort(key=lambda r: -r.rerank_score)

        final_results = [r.result for r in reranked]

        for i, result in enumerate(final_results):
            result.rank = i + 1
            result.metadata = {**result.metadata, "rerank_score": reranked[i].rerank_score}

        if top_k:
            final_results = final_results[:top_k]

        logger.debug(f"Reranked {len(results)} results to {len(final_results)} (strategy: {self.config.strategy})")

        return final_results

    def rerank_response(
        self,
        response: SearchResponse,
        top_k: Optional[int] = None,
    ) -> SearchResponse:
        """
        Rerank results within a SearchResponse.

        Args:
            response: SearchResponse to rerank.
            top_k: Return only top K results.

        Returns:
            New SearchResponse with reranked results.
        """
        reranked_results = self.rerank(response.query, response.results, top_k)
        return SearchResponse(
            query=response.query,
            results=reranked_results,
            total_results=len(reranked_results),
            search_metadata={**response.search_metadata, "reranked": True},
        )


def create_reranker(
    strategy: str = "combined",
    backend_score_weight: float = 0.4,
    term_overlap_weight: float = 0.3,
    source_priority_weight: float = 0.2,
    metadata_match_weight: float = 0.1,
    source_priority: Optional[Dict[str, float]] = None,
    metadata_boosts: Optional[Dict[str, Dict[Any, float]]] = None,
    min_score_threshold: float = 0.0,
) -> Reranker:
    """
    Factory function to create Reranker.

    Args:
        strategy: One of "backend_score", "term_overlap", "source_priority", 
                  "metadata_match", "combined".
        backend_score_weight: Weight for backend score in combined strategy.
        term_overlap_weight: Weight for term overlap in combined strategy.
        source_priority_weight: Weight for source priority in combined strategy.
        metadata_match_weight: Weight for metadata match in combined strategy.
        source_priority: Dict mapping source -> priority score (0-1).
        metadata_boosts: Dict mapping metadata_field -> {value: boost_score}.
        min_score_threshold: Minimum rerank score to keep result.

    Returns:
        Configured Reranker instance.
    """
    try:
        strat = RerankStrategy(strategy)
    except ValueError:
        raise ValueError(f"Unknown strategy: {strategy}. Available: {[s.value for s in RerankStrategy]}")

    weights = RerankWeights(
        backend_score=backend_score_weight,
        term_overlap=term_overlap_weight,
        source_priority=source_priority_weight,
        metadata_match=metadata_match_weight,
    )

    config = RerankConfig(
        strategy=strat,
        weights=weights,
        source_priority=source_priority or {},
        metadata_boosts=metadata_boosts or {},
        min_score_threshold=min_score_threshold,
    )

    return Reranker(config)


__all__ = [
    "RerankStrategy",
    "RerankWeights",
    "RerankConfig",
    "RerankedResult",
    "Reranker",
    "create_reranker",
]
