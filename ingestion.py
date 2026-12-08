"""
RAG document ingestion and preparation.

Prepares knowledge documents for retrieval. Does NOT create vector database.
Preferred retrieval: PostgreSQL Full-Text Search (via backend API).

If backend ingestion/search APIs are unavailable, this module provides
local preparation only. Backend contract MUST be confirmed before
production use.

MISSING BACKEND CONTRACT:
- Document upload endpoint and payload schema
- Search/query endpoint and response schema
- Document metadata schema (tags, categories, access control)
- Chunking strategy preferences (size, overlap, separators)
- Re-indexing / update / delete operations
- Authentication and authorization for document access
"""

import logging
import hashlib
import mimetypes
from typing import Optional, List, Dict, Any, BinaryIO, Iterator
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class IngestionError(Exception):
    """Base exception for ingestion errors."""
    pass


class UnsupportedFormatError(IngestionError):
    """Raised when document format is not supported."""
    pass


class ProcessingError(IngestionError):
    """Raised when document processing fails."""
    pass


class MissingBackendContractError(IngestionError):
    """Raised when required backend API is not available."""
    def __init__(self, operation: str):
        super().__init__(
            f"MISSING BACKEND CONTRACT: {operation} requires backend API. "
            "Confirm backend ingestion/search endpoints before use."
        )
        self.operation = operation


class DocumentFormat(str, Enum):
    """Supported document formats."""
    PDF = "pdf"
    TXT = "txt"
    MD = "md"
    HTML = "html"
    JSON = "json"
    CSV = "csv"
    DOCX = "docx"

    @classmethod
    def from_path(cls, path: Path) -> "DocumentFormat":
        ext = path.suffix.lower().lstrip(".")
        for fmt in cls:
            if fmt.value == ext:
                return fmt
        mime, _ = mimetypes.guess_type(str(path))
        if mime:
            if "pdf" in mime:
                return cls.PDF
            if "text" in mime or "markdown" in mime:
                return cls.TXT
        raise UnsupportedFormatError(f"Cannot determine format for: {path}")


@dataclass
class DocumentChunk:
    """A single chunk of processed document."""
    content: str
    chunk_index: int
    start_char: int
    end_char: int
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "chunk_index": self.chunk_index,
            "start_char": self.start_char,
            "end_char": self.end_char,
            "metadata": self.metadata,
        }


@dataclass
class ProcessedDocument:
    """Processed document ready for indexing."""
    doc_id: str
    source_path: str
    format: DocumentFormat
    title: Optional[str]
    full_text: str
    chunks: List[DocumentChunk]
    metadata: Dict[str, Any] = field(default_factory=dict)
    content_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "source_path": self.source_path,
            "format": self.format.value,
            "title": self.title,
            "full_text": self.full_text,
            "chunks": [c.to_dict() for c in self.chunks],
            "metadata": self.metadata,
            "content_hash": self.content_hash,
        }


class DocumentProcessor(ABC):
    """Abstract base for document format processors."""

    @abstractmethod
    def extract_text(self, file_bytes: bytes) -> str:
        """Extract plain text from document bytes."""
        pass

    @abstractmethod
    def extract_metadata(self, file_bytes: bytes) -> Dict[str, Any]:
        """Extract document metadata (title, author, etc.)."""
        pass


class TextProcessor(DocumentProcessor):
    """Processor for plain text and markdown files."""

    def extract_text(self, file_bytes: bytes) -> str:
        for encoding in ["utf-8", "utf-16", "latin-1", "cp1252"]:
            try:
                return file_bytes.decode(encoding)
            except UnicodeDecodeError:
                continue
        return file_bytes.decode("utf-8", errors="replace")

    def extract_metadata(self, file_bytes: bytes) -> Dict[str, Any]:
        text = self.extract_text(file_bytes)
        lines = text.split("\n")
        title = lines[0].strip() if lines else None
        if title and title.startswith("# "):
            title = title[2:].strip()
        return {"title": title, "line_count": len(lines)}


class PDFProcessor(DocumentProcessor):
    """Processor for PDF files."""

    def __init__(self):
        self._fitz = None

    def _get_fitz(self):
        if self._fitz is None:
            import fitz
            self._fitz = fitz
        return self._fitz

    def extract_text(self, file_bytes: bytes) -> str:
        fitz = self._get_fitz()
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        texts = []
        for page in doc:
            texts.append(page.get_text())
        doc.close()
        return "\n\n".join(texts)

    def extract_metadata(self, file_bytes: bytes) -> Dict[str, Any]:
        fitz = self._get_fitz()
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        meta = doc.metadata or {}
        page_count = doc.page_count
        doc.close()
        return {
            "title": meta.get("title"),
            "author": meta.get("author"),
            "subject": meta.get("subject"),
            "creator": meta.get("creator"),
            "producer": meta.get("producer"),
            "creation_date": meta.get("creationDate"),
            "modification_date": meta.get("modDate"),
            "page_count": page_count,
        }


class DocumentProcessorFactory:
    """Factory for document processors."""

    _processors: Dict[DocumentFormat, DocumentProcessor] = {}

    @classmethod
    def get_processor(cls, fmt: DocumentFormat) -> DocumentProcessor:
        if fmt not in cls._processors:
            if fmt in (DocumentFormat.TXT, DocumentFormat.MD):
                cls._processors[fmt] = TextProcessor()
            elif fmt == DocumentFormat.PDF:
                cls._processors[fmt] = PDFProcessor()
            else:
                raise UnsupportedFormatError(f"No processor for format: {fmt}")
        return cls._processors[fmt]


class ChunkingStrategy(ABC):
    """Abstract base for chunking strategies."""

    @abstractmethod
    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[DocumentChunk]:
        """Split text into chunks."""
        pass


class FixedSizeChunker(ChunkingStrategy):
    """Fixed-size chunking with overlap."""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separator: str = "\n\n",
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separator = separator

    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[DocumentChunk]:
        if not text.strip():
            return []

        chunks = []
        start = 0
        chunk_index = 0

        while start < len(text):
            end = start + self.chunk_size

            if end < len(text):
                sep_pos = text.rfind(self.separator, start, end)
                if sep_pos != -1 and sep_pos > start:
                    end = sep_pos + len(self.separator)

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append(DocumentChunk(
                    content=chunk_text,
                    chunk_index=chunk_index,
                    start_char=start,
                    end_char=end,
                    metadata={**metadata, "chunking_strategy": "fixed_size"},
                ))
                chunk_index += 1

            start = end - self.chunk_overlap
            if start >= len(text):
                break

        return chunks


class SemanticChunker(ChunkingStrategy):
    """Semantic chunking by paragraphs/sections."""

    def __init__(
        self,
        max_chunk_size: int = 1500,
        min_chunk_size: int = 100,
    ):
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size

    def chunk(self, text: str, metadata: Dict[str, Any]) -> List[DocumentChunk]:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks = []
        current_chunk = ""
        start_char = 0
        chunk_index = 0

        for para in paragraphs:
            if len(current_chunk) + len(para) + 2 <= self.max_chunk_size:
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para
            else:
                if current_chunk and len(current_chunk) >= self.min_chunk_size:
                    chunks.append(DocumentChunk(
                        content=current_chunk,
                        chunk_index=chunk_index,
                        start_char=start_char,
                        end_char=start_char + len(current_chunk),
                        metadata={**metadata, "chunking_strategy": "semantic"},
                    ))
                    chunk_index += 1
                    start_char += len(current_chunk) + 2

                current_chunk = para

        if current_chunk and len(current_chunk) >= self.min_chunk_size:
            chunks.append(DocumentChunk(
                content=current_chunk,
                chunk_index=chunk_index,
                start_char=start_char,
                end_char=start_char + len(current_chunk),
                metadata={**metadata, "chunking_strategy": "semantic"},
            ))

        return chunks


class DocumentIngestor:
    """
    Main ingestion pipeline.

    Processes documents -> chunks them -> prepares for search indexing.
    Does NOT create vector embeddings or connect to PostgreSQL directly.
    """

    def __init__(
        self,
        chunker: Optional[ChunkingStrategy] = None,
        backend_client: Optional[Any] = None,
    ):
        """
        Initialize ingestor.

        Args:
            chunker: Chunking strategy. Defaults to FixedSizeChunker.
            backend_client: Optional backend API client for direct ingestion.
                           If not provided, documents are prepared locally only.
        """
        self.chunker = chunker or FixedSizeChunker()
        self.backend_client = backend_client

    def process_file(self, file_path: str, **metadata) -> ProcessedDocument:
        """
        Process a document file.

        Args:
            file_path: Path to document.
            **metadata: Additional metadata (tags, category, source, etc.)

        Returns:
            ProcessedDocument ready for indexing.
        """
        path = Path(file_path)
        if not path.exists():
            raise ProcessingError(f"File not found: {file_path}")
        if not path.is_file():
            raise ProcessingError(f"Not a file: {file_path}")

        file_bytes = path.read_bytes()
        return self.process_bytes(file_bytes, path.name, source_path=str(path), **metadata)

    def process_bytes(
        self,
        file_bytes: bytes,
        filename: str,
        source_path: Optional[str] = None,
        **metadata
    ) -> ProcessedDocument:
        """
        Process document from bytes.

        Args:
            file_bytes: Raw file contents.
            filename: Original filename (used for format detection).
            source_path: Optional source path.
            **metadata: Additional metadata.

        Returns:
            ProcessedDocument ready for indexing.
        """
        fmt = DocumentFormat.from_path(Path(filename))
        processor = DocumentProcessorFactory.get_processor(fmt)

        full_text = processor.extract_text(file_bytes)
        if not full_text.strip():
            raise ProcessingError(f"No text extracted from: {filename}")

        doc_metadata = {**processor.extract_metadata(file_bytes), **metadata}
        doc_metadata.setdefault("filename", filename)
        doc_metadata.setdefault("format", fmt.value)

        content_hash = hashlib.sha256(full_text.encode("utf-8")).hexdigest()[:16]
        doc_id = f"{fmt.value}_{content_hash}"

        chunks = self.chunker.chunk(full_text, doc_metadata)

        return ProcessedDocument(
            doc_id=doc_id,
            source_path=source_path or filename,
            format=fmt,
            title=doc_metadata.get("title"),
            full_text=full_text,
            chunks=chunks,
            metadata=doc_metadata,
            content_hash=content_hash,
        )

    def process_directory(
        self,
        dir_path: str,
        recursive: bool = True,
        **default_metadata
    ) -> List[ProcessedDocument]:
        """
        Process all supported documents in a directory.

        Args:
            dir_path: Directory path.
            recursive: Whether to recurse into subdirectories.
            **default_metadata: Default metadata for all documents.

        Returns:
            List of ProcessedDocument.
        """
        path = Path(dir_path)
        if not path.exists() or not path.is_dir():
            raise ProcessingError(f"Not a directory: {dir_path}")

        pattern = "**/*" if recursive else "*"
        documents = []

        for file_path in path.glob(pattern):
            if file_path.is_file():
                try:
                    fmt = DocumentFormat.from_path(file_path)
                    doc = self.process_file(str(file_path), **default_metadata)
                    documents.append(doc)
                    logger.info(f"Processed: {file_path} ({len(doc.chunks)} chunks)")
                except UnsupportedFormatError:
                    logger.debug(f"Skipping unsupported: {file_path}")
                except Exception as e:
                    logger.warning(f"Failed to process {file_path}: {e}")

        return documents

    async def ingest_to_backend(self, document: ProcessedDocument) -> Dict[str, Any]:
        """
        Ingest processed document to backend via API.

        REQUIRES BACKEND CONTRACT: Backend must provide ingestion endpoint.

        Args:
            document: ProcessedDocument to ingest.

        Returns:
            Backend response.

        Raises:
            MissingBackendContractError: If backend_client not configured.
        """
        if not self.backend_client:
            raise MissingBackendContractError("ingest_to_backend")

        return await self.backend_client.ingest_document(document.to_dict())

    async def search_backend(
        self,
        query: str,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search backend via API.

        REQUIRES BACKEND CONTRACT: Backend must provide search endpoint.

        Args:
            query: Search query.
            limit: Maximum results.
            filters: Optional metadata filters.

        Returns:
            List of search results.

        Raises:
            MissingBackendContractError: If backend_client not configured.
        """
        if not self.backend_client:
            raise MissingBackendContractError("search_backend")

        return await self.backend_client.search(query, limit, filters)

    def prepare_for_postgres_fts(self, document: ProcessedDocument) -> Dict[str, Any]:
        """
        Prepare document for PostgreSQL Full-Text Search indexing.

        Returns a dict suitable for direct PostgreSQL insertion via backend.
        Does NOT connect to PostgreSQL directly.

        Args:
            document: ProcessedDocument.

        Returns:
            Dict with FTS-ready fields.
        """
        return {
            "doc_id": document.doc_id,
            "source_path": document.source_path,
            "format": document.format.value,
            "title": document.title,
            "content": document.full_text,
            "content_tsv": "to_tsvector('english', %s)",  # Placeholder for backend
            "chunks": [
                {
                    "chunk_index": c.chunk_index,
                    "content": c.content,
                    "content_tsv": "to_tsvector('english', %s)",  # Placeholder
                    "metadata": c.metadata,
                }
                for c in document.chunks
            ],
            "metadata": document.metadata,
            "content_hash": document.content_hash,
        }

    def prepare_for_vector_search(self, document: ProcessedDocument) -> Dict[str, Any]:
        """
        Prepare document for vector search indexing.

        WARNING: Vector search is NOT the preferred architecture.
        Only use if backend explicitly requires embeddings.

        Args:
            document: ProcessedDocument.

        Returns:
            Dict with chunks ready for embedding.
        """
        logger.warning("Vector search preparation requested. Preferred: PostgreSQL FTS.")
        return {
            "doc_id": document.doc_id,
            "chunks": [
                {
                    "chunk_id": f"{document.doc_id}_chunk_{c.chunk_index}",
                    "content": c.content,
                    "metadata": {**c.metadata, "doc_id": document.doc_id},
                }
                for c in document.chunks
            ],
        }


def create_ingestor(
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    strategy: str = "fixed",
    backend_client: Optional[Any] = None,
) -> DocumentIngestor:
    """
    Factory function to create configured DocumentIngestor.

    Args:
        chunk_size: Target chunk size (fixed strategy).
        chunk_overlap: Overlap between chunks (fixed strategy).
        strategy: "fixed" or "semantic".
        backend_client: Optional backend API client.

    Returns:
        Configured DocumentIngestor.
    """
    if strategy == "semantic":
        chunker = SemanticChunker(max_chunk_size=chunk_size)
    else:
        chunker = FixedSizeChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    return DocumentIngestor(chunker=chunker, backend_client=backend_client)


def process_document(file_path: str, ingestor: Optional[DocumentIngestor] = None, **metadata) -> ProcessedDocument:
    """
    Convenience function to process a single document.

    Args:
        file_path: Path to document.
        ingestor: Optional pre-configured DocumentIngestor.
        **metadata: Document metadata (category, tags, etc.).

    Returns:
        ProcessedDocument.
    """
    if ingestor is None:
        ingestor = create_ingestor()
    return ingestor.process_file(file_path, **metadata)


def process_documents(dir_path: str, ingestor: Optional[DocumentIngestor] = None, **default_metadata) -> List[ProcessedDocument]:
    """
    Convenience function to process directory of documents.

    Args:
        dir_path: Directory path.
        ingestor: Optional pre-configured DocumentIngestor.
        **default_metadata: Default metadata for all documents.

    Returns:
        List of ProcessedDocument.
    """
    if ingestor is None:
        ingestor = create_ingestor()
    return ingestor.process_directory(dir_path, **default_metadata)