"""
RAG Tool for Mahila Udyam AI Engine.

Exposes the RAG pipeline as an AI tool.

Flow:
    User Question
         ↓
    RAG Tool (this file)
         ↓
    RAG Pipeline (rag/ modules)
         ↓
    Retrieval
         ↓
    Context Builder
         ↓
    Sarvam-105B
         ↓
    Grounded Answer

Returns:
    - answer
    - sources
    - relevant context metadata
    - uncertainty when appropriate
"""

import os
import logging
from typing import Optional
from dataclasses import dataclass, field
from pathlib import Path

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


# Sarvam LLM Configuration
SARVAM_API_KEY = _get_env("SARVAM_API_KEY")
SARVAM_BASE_URL = _get_env("SARVAM_BASE_URL", "https://api.sarvam.ai/v1").rstrip("/")
SARVAM_MODEL = _get_env("SARVAM_MODEL", "sarvam-105b")
SARVAM_TIMEOUT = float(_get_env("SARVAM_TIMEOUT", "60"))
SARVAM_MAX_RETRIES = int(_get_env("SARVAM_MAX_RETRIES", "3"))


@dataclass
class RAGSource:
    """Source document used in RAG answer."""
    document_id: str
    title: str
    content_snippet: str
    score: float
    metadata: dict = field(default_factory=dict)


@dataclass
class RAGContextMetadata:
    """Metadata about retrieved context."""
    total_documents: int = 0
    total_chunks: int = 0
    top_score: float = 0.0
    avg_score: float = 0.0
    retrieval_time_ms: float = 0.0
    reranking_time_ms: float = 0.0


@dataclass
class RAGResult:
    """Structured result from RAG pipeline."""
    answer: str
    sources: list[RAGSource] = field(default_factory=list)
    context_metadata: RAGContextMetadata = field(default_factory=RAGContextMetadata)
    uncertainty: str = ""
    raw_response: dict = field(default_factory=dict)


class RAGToolError(Exception):
    """Base exception for RAG tool errors."""
    pass


class RAGAuthenticationError(RAGToolError):
    """Raised when API authentication fails."""
    pass


class RAGTimeoutError(RAGToolError):
    """Raised when request times out."""
    pass


class RAGPipelineError(RAGToolError):
    """Raised when RAG pipeline fails."""
    pass


class RAGClient:
    """
    Client for RAG pipeline.

    Usage:
        client = RAGClient()
        result = await client.ask("What is GST?", business_id="biz_123")
        print(result.answer)
        print(result.sources)
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = SARVAM_TIMEOUT,
        max_retries: int = SARVAM_MAX_RETRIES,
    ):
        """
        Initialize RAG client.

        Args:
            api_key: Sarvam API key. If not provided, reads from SARVAM_API_KEY env var.
            base_url: API base URL. If not provided, reads from SARVAM_BASE_URL env var.
            model: Model name. If not provided, reads from SARVAM_MODEL env var.
            timeout: Request timeout in seconds.
            max_retries: Maximum number of retry attempts for transient errors.

        Raises:
            ValueError: If API key is not provided and not found in environment.
        """
        self.api_key = api_key or SARVAM_API_KEY
        if not self.api_key:
            raise ValueError(
                "Sarvam API key is required. Set SARVAM_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.base_url = (base_url or SARVAM_BASE_URL).rstrip("/")
        self.model = model or SARVAM_MODEL
        self.timeout = timeout
        self.max_retries = max_retries

        import httpx
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(timeout),
        )

        logger.info(f"RAGClient initialized: model={self.model}, base_url={self.base_url}")

    async def close(self):
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "RAGClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def _make_request(
        self,
        endpoint: str,
        payload: dict,
    ) -> dict:
        """
        Make HTTP request with retry logic.

        Args:
            endpoint: API endpoint path.
            payload: Request payload.

        Returns:
            Parsed JSON response.

        Raises:
            RAGAuthenticationError: On 401.
            RAGTimeoutError: On timeout.
            RAGPipelineError: On other HTTP errors.
        """
        import httpx
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await self._client.post(endpoint, json=payload)

                if response.status_code == 401:
                    raise RAGAuthenticationError("Invalid API key")
                elif response.status_code >= 500:
                    raise RAGPipelineError(
                        f"Server error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )
                elif response.status_code >= 400:
                    raise RAGPipelineError(
                        f"Client error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )

                return response.json()

            except httpx.TimeoutException as e:
                last_exception = RAGTimeoutError(f"Request timed out after {self.timeout}s")
                logger.warning(f"Attempt {attempt + 1} timed out: {e}")
            except httpx.RequestError as e:
                last_exception = RAGToolError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
            except (RAGAuthenticationError, RAGPipelineError):
                raise

            if attempt < self.max_retries:
                import asyncio
                await asyncio.sleep(2 ** attempt)

        raise last_exception or RAGToolError("Max retries exceeded")

    async def ask(
        self,
        question: str,
        business_id: str,
        top_k: int = 5,
        use_reranking: bool = True,
        conversation_history: Optional[list[dict]] = None,
    ) -> RAGResult:
        """
        Ask a question using the RAG pipeline.

        Args:
            question: User's question
            business_id: Business identifier for scoping retrieval
            top_k: Number of top chunks to retrieve
            use_reranking: Whether to use reranking
            conversation_history: Optional previous messages for context

        Returns:
            RAGResult with answer, sources, metadata, uncertainty

        Raises:
            RAGToolError: On any API or network error
        """
        # Build prompt with RAG context
        # This will be expanded when rag/ modules are implemented
        system_instruction = """You are a helpful assistant for Mahila Udyam Digital Setu.
Answer questions using ONLY the provided context from the knowledge base.
If the context doesn't contain enough information, say so explicitly.
Cite sources using [document_id] format."""

        # TODO: Replace with actual RAG pipeline calls once rag/ modules are implemented
        # Example pipeline:
        # 1. Embed question: query_embedding = await embedding_client.embed(question)
        # 2. Retrieve chunks: chunks = await retrival.search(query_embedding, business_id, top_k)
        # 3. Rerank: if use_reranking: chunks = await reranking.rerank(question, chunks)
        # 4. Build context: context = await context_builder.build(chunks)
        # 5. Call LLM: answer = await self._call_llm(question, context, conversation_history)

        # For now, return a placeholder indicating RAG pipeline not yet implemented
        context = "RAG pipeline not yet implemented. Knowledge base modules in rag/ are empty."

        # Call Sarvam-105B
        user_prompt = f"""CONTEXT:
{context}

QUESTION:
{question}

Answer based on the context above. If context is insufficient, state what information is missing."""

        response_text = await self._call_llm(user_prompt, system_instruction, conversation_history)

        return RAGResult(
            answer=response_text,
            sources=[],
            context_metadata=RAGContextMetadata(),
            uncertainty="RAG pipeline not yet implemented. No knowledge base available.",
        )

    async def _call_llm(
        self,
        user_prompt: str,
        system_instruction: str,
        conversation_history: Optional[list[dict]] = None,
    ) -> str:
        """Call Sarvam-105B for answer generation."""
        messages = [{"role": "system", "content": system_instruction}]

        if conversation_history:
            for msg in conversation_history:
                messages.append(msg)

        messages.append({"role": "user", "content": user_prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 1024,
        }

        response_data = await self._make_request("/chat/completions", payload)

        try:
            choices = response_data.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
        except Exception:
            pass

        return "No response generated."

    async def search_only(
        self,
        query: str,
        business_id: str,
        top_k: int = 10,
    ) -> list[RAGSource]:
        """
        Search knowledge base without LLM generation.

        Args:
            query: Search query
            business_id: Business identifier
            top_k: Number of results

        Returns:
            List of RAGSource documents
        """
        # TODO: Implement when rag/ modules are ready
        # 1. Embed query
        # 2. Vector search
        # 3. Return sources
        logger.warning("RAG search_only not implemented - rag/ modules empty")
        return []

    async def add_document(
        self,
        business_id: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> str:
        """
        Add document to knowledge base.

        Args:
            business_id: Business identifier
            content: Document content
            metadata: Optional metadata

        Returns:
            Document ID
        """
        # TODO: Implement when rag/ingestion.py is ready
        raise RAGPipelineError("RAG ingestion not implemented - rag/ingestion.py is empty")


# Convenience functions for direct use
async def ask(
    question: str,
    business_id: str,
    top_k: int = 5,
    use_reranking: bool = True,
    conversation_history: Optional[list[dict]] = None,
) -> RAGResult:
    """Ask a question using the RAG pipeline."""
    async with RAGClient() as client:
        return await client.ask(question, business_id, top_k, use_reranking, conversation_history)


async def search(
    query: str,
    business_id: str,
    top_k: int = 10,
) -> list[RAGSource]:
    """Search knowledge base without LLM generation."""
    async with RAGClient() as client:
        return await client.search_only(query, business_id, top_k)


async def ingest_document(
    business_id: str,
    content: str,
    metadata: Optional[dict] = None,
) -> str:
    """Add document to knowledge base."""
    async with RAGClient() as client:
        return await client.add_document(business_id, content, metadata)