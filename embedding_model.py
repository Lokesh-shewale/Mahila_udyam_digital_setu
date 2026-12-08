"""
Embedding Model Abstraction.

CURRENT ARCHITECTURE: PostgreSQL Full-Text Search (FTS)

This project uses PostgreSQL FTS as the primary retrieval mechanism for RAG.
Embedding models are NOT currently required for the primary retrieval flow.

This module exists to:
1. Document the architectural decision
2. Provide a clean abstraction if embeddings become necessary for:
   - Hybrid search (FTS + vector)
   - Semantic similarity beyond FTS
   - Specific use cases requiring embeddings
3. Prevent accidental loading of unnecessary models

IMPORTANT: This is NOT an LLM module.
The project's primary LLM is Sarvam-105B.
This module concerns embeddings ONLY.

DO NOT:
- Load or install embedding models unless explicitly required
- Use this module for text generation
- Implement embeddings "just in case"

If embeddings are needed in the future:
- Implement EmbeddingProvider interface
- Use approved provider (sentence-transformers, OpenAI, Cohere, etc.)
- Keep model loading lazy and configurable

See rag/embeddings.py for the current embedding abstraction (if any).
See rag/retrieval.py for the retrieval abstraction.
"""

from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass
from abc import ABC, abstractmethod
from enum import Enum


class EmbeddingNotConfiguredError(RuntimeError):
    """Raised when embedding operations are attempted but not configured."""
    pass


class EmbeddingProviderType(str, Enum):
    """Supported embedding provider types (future use)."""
    SENTENCE_TRANSFORMERS = "sentence_transformers"
    OPENAI = "openai"
    COHERE = "cohere"
    HUGGINGFACE = "huggingface"
    CUSTOM = "custom"


@dataclass
class EmbeddingConfig:
    """Configuration for embedding model (future use)."""
    provider: EmbeddingProviderType
    model_name: str
    dimension: int
    max_sequence_length: int = 512
    batch_size: int = 32
    normalize: bool = True
    device: Optional[str] = None
    api_key: Optional[str] = None
    extra_params: Dict[str, Any] = None

    def __post_init__(self):
        if self.extra_params is None:
            self.extra_params = {}


@dataclass
class EmbeddingResult:
    """Result of embedding computation."""
    embeddings: List[List[float]]
    model_name: str
    dimension: int
    token_count: Optional[int] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class EmbeddingProvider(ABC):
    """
    Abstract embedding provider.

    NOT IMPLEMENTED - PostgreSQL FTS is used instead.

    If embeddings become necessary, implement this interface
    for your chosen provider.
    """

    @abstractmethod
    def embed(self, texts: List[str]) -> EmbeddingResult:
        """
        Compute embeddings for texts.

        NOT IMPLEMENTED - PostgreSQL FTS does not require embeddings.
        """
        raise EmbeddingNotConfiguredError(
            "Embedding provider not configured. "
            "Current architecture uses PostgreSQL FTS for retrieval. "
            "Embeddings are not required for the primary RAG flow. "
            "If embeddings are needed, implement EmbeddingProvider for your provider."
        )

    @abstractmethod
    def embed_single(self, text: str) -> List[float]:
        """Compute embedding for single text. NOT IMPLEMENTED."""
        raise EmbeddingNotConfiguredError("Embedding provider not configured.")

    @abstractmethod
    def get_dimension(self) -> int:
        """Get embedding dimension. NOT IMPLEMENTED."""
        raise EmbeddingNotConfiguredError("Embedding provider not configured.")

    @abstractmethod
    def get_model_name(self) -> str:
        """Get model name. NOT IMPLEMENTED."""
        raise EmbeddingNotConfiguredError("Embedding provider not configured.")

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is available. NOT IMPLEMENTED."""
        return False


class NoOpEmbeddingProvider(EmbeddingProvider):
    """
    No-op embedding provider that raises clear errors.

    Use this when embeddings are not needed (current architecture).
    """

    def embed(self, texts: List[str]) -> EmbeddingResult:
        raise EmbeddingNotConfiguredError(
            "Embedding provider not configured. "
            "Current architecture uses PostgreSQL FTS for retrieval. "
            "Embeddings are not required for the primary RAG flow. "
            "Do not load embedding models without explicit requirement."
        )

    def embed_single(self, text: str) -> List[float]:
        raise EmbeddingNotConfiguredError("Embedding provider not configured.")

    def get_dimension(self) -> int:
        raise EmbeddingNotConfiguredError("Embedding provider not configured.")

    def get_model_name(self) -> str:
        raise EmbeddingNotConfiguredError("Embedding provider not configured.")

    def is_available(self) -> bool:
        return False


def create_embedding_provider(
    config: Optional[EmbeddingConfig] = None,
    enabled: bool = False,
    **kwargs: Any
) -> EmbeddingProvider:
    """
    Factory function to create embedding provider.

    Args:
        config: EmbeddingConfig for provider (future use).
        enabled: Must be True to create a real provider (not implemented).
        **kwargs: Additional configuration.

    Returns:
        EmbeddingProvider instance (NoOpEmbeddingProvider if disabled).

    Raises:
        ValueError: If enabled=True (no implementation exists).
    """
    if enabled:
        raise ValueError(
            "Embedding provider not implemented. "
            "Current architecture uses PostgreSQL FTS. "
            "Set enabled=False or implement EmbeddingProvider for your provider."
        )
    return NoOpEmbeddingProvider()


__all__ = [
    "EmbeddingNotConfiguredError",
    "EmbeddingProviderType",
    "EmbeddingConfig",
    "EmbeddingResult",
    "EmbeddingProvider",
    "NoOpEmbeddingProvider",
    "create_embedding_provider",
]