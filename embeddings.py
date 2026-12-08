"""
Embeddings Tool for Mahila Udyam AI Engine.

Provides an abstraction for embedding operations ONLY if required by the final RAG architecture.

CURRENT ARCHITECTURE DECISION:
------------------------------
The project uses PostgreSQL Full-Text Search as the primary retrieval mechanism.
Vector embeddings are NOT currently required.

Sarvam-105B is the project's LLM. Embeddings are separate from the LLM.

This module provides a clean interface/placeholder. It does NOT:
- Introduce an unnecessary vector embedding pipeline
- Invent an embedding provider
- Implement fake functionality

If the architecture changes to require vector search (e.g., hybrid search),
implement the actual embedding provider here with proper configuration.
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
class EmbeddingResult:
    """Result from embedding generation."""
    embeddings: list[list[float]]
    model: str
    dimensions: int
    tokens_used: int = 0


class EmbeddingProvider(ABC):
    """Abstract base class for embedding providers."""

    @abstractmethod
    async def embed(self, texts: list[str]) -> EmbeddingResult:
        """Generate embeddings for a list of texts."""
        pass

    @abstractmethod
    async def embed_query(self, query: str) -> list[float]:
        """Generate embedding for a single query."""
        pass

    @abstractmethod
    def get_dimensions(self) -> int:
        """Return embedding dimensions."""
        pass


class EmbeddingsToolError(Exception):
    """Base exception for embeddings tool errors."""
    pass


class EmbeddingsNotConfiguredError(EmbeddingsToolError):
    """Raised when embeddings are not configured/required."""
    pass


class EmbeddingsClient:
    """
    Client for embedding operations.

    CURRENT STATUS: Not configured - using PostgreSQL Full-Text Search instead.

    Usage (when implemented):
        client = EmbeddingsClient()
        result = await client.embed(["text 1", "text 2"])
        query_embedding = await client.embed_query("search query")
    """

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 3,
    ):
        """
        Initialize Embeddings client.

        Args:
            provider: Embedding provider name (e.g., "openai", "cohere", "sentence-transformers", "sarvam")
            api_key: Provider API key
            base_url: Provider base URL
            model: Embedding model name
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts

        Note:
            Currently raises EmbeddingsNotConfiguredError because the project
            uses PostgreSQL Full-Text Search, not vector embeddings.
        """
        self.provider = provider or _get_env("EMBEDDING_PROVIDER")
        self.api_key = api_key or _get_env("EMBEDDING_API_KEY")
        self.base_url = (base_url or _get_env("EMBEDDING_BASE_URL", "")).rstrip("/")
        self.model = model or _get_env("EMBEDDING_MODEL")
        self.timeout = timeout
        self.max_retries = max_retries

        if not self.provider:
            logger.warning(
                "EmbeddingsClient initialized but EMBEDDING_PROVIDER not set. "
                "Project currently uses PostgreSQL Full-Text Search. "
                "Embeddings are not required unless architecture changes to hybrid/vector search."
            )

    async def embed(self, texts: list[str]) -> EmbeddingResult:
        """
        Generate embeddings for a list of texts.

        Raises:
            EmbeddingsNotConfiguredError: Embeddings not configured for current architecture
        """
        raise EmbeddingsNotConfiguredError(
            "Embeddings not configured. Current architecture uses PostgreSQL Full-Text Search. "
            "Set EMBEDDING_PROVIDER environment variable if vector embeddings are required."
        )

    async def embed_query(self, query: str) -> list[float]:
        """
        Generate embedding for a single query.

        Raises:
            EmbeddingsNotConfiguredError: Embeddings not configured for current architecture
        """
        raise EmbeddingsNotConfiguredError(
            "Embeddings not configured. Current architecture uses PostgreSQL Full-Text Search. "
            "Set EMBEDDING_PROVIDER environment variable if vector embeddings are required."
        )

    def get_dimensions(self) -> int:
        """Return embedding dimensions."""
        raise EmbeddingsNotConfiguredError(
            "Embeddings not configured. Current architecture uses PostgreSQL Full-Text Search."
        )

    async def __aenter__(self) -> "EmbeddingsClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


# Convenience functions
async def embed(texts: list[str]) -> EmbeddingResult:
    """Generate embeddings (not configured - uses PostgreSQL FTS)."""
    async with EmbeddingsClient() as client:
        return await client.embed(texts)


async def embed_query(query: str) -> list[float]:
    """Generate query embedding (not configured - uses PostgreSQL FTS)."""
    async with EmbeddingsClient() as client:
        return await client.embed_query(query)


# Future implementation guide:
#
# When vector embeddings are required (e.g., hybrid search):
#
# 1. Set environment variables:
#    EMBEDDING_PROVIDER=openai|cohere|sentence-transformers|sarvam
#    EMBEDDING_API_KEY=...
#    EMBEDDING_BASE_URL=...
#    EMBEDDING_MODEL=...
#
# 2. Implement concrete provider class:
#
# class OpenAIEmbeddingProvider(EmbeddingProvider):
#     def __init__(self, api_key: str, model: str = "text-embedding-3-small", ...):
#         ...
#
#     async def embed(self, texts: list[str]) -> EmbeddingResult:
#         # Call OpenAI embeddings API
#         ...
#
#     async def embed_query(self, query: str) -> list[float]:
#         return (await self.embed([query])).embeddings[0]
#
#     def get_dimensions(self) -> int:
#         return 1536  # text-embedding-3-small
#
# 3. Update EmbeddingsClient to instantiate the provider based on EMBEDDING_PROVIDER