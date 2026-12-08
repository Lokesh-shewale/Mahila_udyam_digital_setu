"""
Invoice OCR using Sarvam Document AI/OCR service.

This module provides OCR functionality for invoice processing using the
Sarvam Document AI service.

IMPORTANT: The exact Sarvam Document AI/OCR API contract is NOT available.
The following details are MISSING and must be confirmed from actual
Sarvam API documentation/SDK before this module can be fully implemented:

MISSING SARVAM OCR API CONTRACT:
- Exact base URL for Document AI/OCR (may differ from LLM API)
- Authentication method for OCR endpoints
- OCR endpoint path and HTTP method
- Request payload schema (file upload: multipart/form-data? base64 JSON?)
- Supported file types and size limits
- Response schema for OCR results
- Available OCR models/languages
- Rate limits, timeout defaults, retry policies for OCR
- Whether async/polling or sync response
- Support for structured extraction (tables, key-value pairs)
- Invoice-specific extraction fields

Once the actual Sarvam Document AI/OCR API contract is available, update
the _make_ocr_request method and request/response models accordingly.

DO NOT INVENT ENDPOINTS, FIELDS, OR SDK METHODS.
"""

import os
import logging
from typing import Optional, List, Dict, Any, BinaryIO
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)


class InvoiceOCRError(Exception):
    """Base exception for Invoice OCR errors."""
    pass


class InvoiceOCRFileError(InvoiceOCRError):
    """Raised when input file is invalid."""
    pass


class InvoiceOCRFileTypeError(InvoiceOCRError):
    """Raised when file type is not supported."""
    pass


class InvoiceOCRAuthenticationError(InvoiceOCRError):
    """Raised when API authentication fails."""
    pass


class InvoiceOCRRateLimitError(InvoiceOCRError):
    """Raised when rate limit is exceeded."""
    pass


class InvoiceOCRTimeoutError(InvoiceOCRError):
    """Raised when request times out."""
    pass


class InvoiceOCRAPIError(InvoiceOCRError):
    """Raised when API returns an error response."""
    def __init__(self, message: str, status_code: int, response_body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class InvoiceOCRMalformedResponseError(InvoiceOCRError):
    """Raised when response cannot be parsed."""
    pass


class SupportedFileType(str, Enum):
    """Supported file types for invoice OCR."""
    PDF = "pdf"
    JPEG = "jpeg"
    JPG = "jpg"
    PNG = "png"
    TIFF = "tiff"
    BMP = "bmp"

    @classmethod
    def from_extension(cls, ext: str) -> "SupportedFileType":
        ext = ext.lower().lstrip(".")
        try:
            return cls(ext)
        except ValueError:
            raise InvoiceOCRFileTypeError(
                f"Unsupported file type: '{ext}'. "
                f"Supported types: {[t.value for t in cls]}"
            )

    @classmethod
    def allowed_extensions(cls) -> List[str]:
        return [t.value for t in cls]


@dataclass
class BoundingBox:
    """Represents a bounding box for detected text."""
    x: float
    y: float
    width: float
    height: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height
        }


@dataclass
class OCRWord:
    """Represents a single recognized word with position."""
    text: str
    confidence: float
    bbox: BoundingBox

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "confidence": self.confidence,
            "bbox": self.bbox.to_dict()
        }


@dataclass
class OCRLine:
    """Represents a line of recognized text."""
    text: str
    confidence: float
    bbox: BoundingBox
    words: List[OCRWord]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "confidence": self.confidence,
            "bbox": self.bbox.to_dict(),
            "words": [w.to_dict() for w in self.words]
        }


@dataclass
class OCRPage:
    """Represents OCR results for a single page."""
    page_number: int
    width: float
    height: float
    lines: List[OCRLine]
    raw_text: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "page_number": self.page_number,
            "width": self.width,
            "height": self.height,
            "lines": [line.to_dict() for line in self.lines],
            "raw_text": self.raw_text
        }


@dataclass
class InvoiceOCRResult:
    """Normalized OCR output for an invoice."""
    file_name: str
    file_type: str
    page_count: int
    pages: List[OCRPage]
    full_text: str
    processing_time_ms: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_name": self.file_name,
            "file_type": self.file_type,
            "page_count": self.page_count,
            "pages": [page.to_dict() for page in self.pages],
            "full_text": self.full_text,
            "processing_time_ms": self.processing_time_ms
        }


class InvoiceOCRRequest(BaseModel):
    """Request model for invoice OCR (schema TBD - Sarvam OCR API contract missing)."""
    model: str = Field(default="document-ocr-v1", description="OCR model to use")
    language: str = Field(default="en", description="Primary language")
    enable_tables: bool = Field(default=True, description="Extract table structures")
    enable_key_value: bool = Field(default=True, description="Extract key-value pairs")
    invoice_mode: bool = Field(default=True, description="Optimize for invoice fields")


class InvoiceOCRResponse(BaseModel):
    """Response model for invoice OCR (schema TBD - Sarvam OCR API contract missing)."""
    request_id: str
    status: str
    pages: List[Dict[str, Any]]
    processing_time_ms: float
    model_version: Optional[str] = None


class InvoiceOCRClient:
    """
    Client for Sarvam Document AI/OCR API.

    Usage:
        client = InvoiceOCRClient()
        result = await client.process_invoice("invoice.pdf")
        print(result.full_text)

    Environment Variables:
        SARVAM_OCR_API_KEY: Required. API key for OCR authentication.
        SARVAM_OCR_BASE_URL: Optional. Base URL for OCR API.
        SARVAM_OCR_TIMEOUT: Optional. Request timeout in seconds (default: 120).
        SARVAM_OCR_MAX_RETRIES: Optional. Max retry attempts (default: 3).

    NOTE: Sarvam OCR API contract is NOT confirmed. This client uses
    placeholder endpoints and schemas that MUST be updated when the
    actual API contract is available.
    """

    DEFAULT_TIMEOUT = 120.0
    DEFAULT_MAX_RETRIES = 3
    MAX_FILE_SIZE_MB = 50

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ):
        """
        Initialize Invoice OCR client.

        Args:
            api_key: Sarvam OCR API key. If not provided, reads from SARVAM_OCR_API_KEY env var.
            base_url: OCR API base URL. If not provided, reads from SARVAM_OCR_BASE_URL env var
                     or defaults to https://api.sarvam.ai/v1 (placeholder - may differ for OCR).
            timeout: Request timeout in seconds.
            max_retries: Maximum number of retry attempts for transient errors.

        Raises:
            ValueError: If API key is not provided and not found in environment.
        """
        self.api_key = api_key or os.getenv("SARVAM_OCR_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Sarvam OCR API key is required. Set SARVAM_OCR_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.base_url = (base_url or os.getenv("SARVAM_OCR_BASE_URL") or "https://api.sarvam.ai/v1").rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
            },
            timeout=httpx.Timeout(timeout),
        )

        logger.info(f"InvoiceOCRClient initialized: base_url={self.base_url}")

    async def close(self):
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "InvoiceOCRClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    def _validate_file(self, file_path: str) -> Path:
        """
        Validate input file exists and is readable.

        Args:
            file_path: Path to the invoice file.

        Returns:
            Validated Path object.

        Raises:
            InvoiceOCRFileError: If file doesn't exist, isn't a file, or can't be read.
        """
        path = Path(file_path)

        if not path.exists():
            raise InvoiceOCRFileError(f"File not found: {file_path}")

        if not path.is_file():
            raise InvoiceOCRFileError(f"Path is not a file: {file_path}")

        try:
            file_size = path.stat().st_size
        except OSError as e:
            raise InvoiceOCRFileError(f"Cannot read file: {e}")

        if file_size == 0:
            raise InvoiceOCRFileError(f"File is empty: {file_path}")

        max_size_bytes = self.MAX_FILE_SIZE_MB * 1024 * 1024
        if file_size > max_size_bytes:
            raise InvoiceOCRFileError(
                f"File too large: {file_size / (1024*1024):.1f}MB "
                f"(max: {self.MAX_FILE_SIZE_MB}MB)"
            )

        return path

    def _validate_file_type(self, path: Path) -> SupportedFileType:
        """
        Validate file type is supported.

        Args:
            path: Validated file path.

        Returns:
            SupportedFileType enum value.

        Raises:
            InvoiceOCRFileTypeError: If file extension is not supported.
        """
        ext = path.suffix.lower().lstrip(".")
        return SupportedFileType.from_extension(ext)

    def _read_file_bytes(self, path: Path) -> bytes:
        """
        Read file contents as bytes.

        Args:
            path: Validated file path.

        Returns:
            File contents as bytes.

        Raises:
            InvoiceOCRFileError: If file cannot be read.
        """
        try:
            return path.read_bytes()
        except OSError as e:
            raise InvoiceOCRFileError(f"Failed to read file: {e}")

    async def _make_ocr_request(
        self,
        file_bytes: bytes,
        file_name: str,
        file_type: str,
        request_params: InvoiceOCRRequest,
    ) -> Dict[str, Any]:
        """
        Make OCR API request to Sarvam Document AI.

        IMPORTANT: The Sarvam OCR API contract is NOT available.
        This method uses a PLACEHOLDER endpoint and request format.
        The actual implementation MUST be updated when the real
        Sarvam Document AI/OCR API contract is confirmed.

        MISSING CONTRACT DETAILS:
        - Exact endpoint path (assumed: /ocr/process or /document-ai/process)
        - Request format: multipart/form-data vs base64 JSON
        - File upload field name
        - How to pass parameters (model, language, invoice_mode, etc.)
        - Response schema

        Args:
            file_bytes: File contents as bytes.
            file_name: Original file name.
            file_type: File type extension.
            request_params: OCR request parameters.

        Returns:
            Parsed JSON response.

        Raises:
            InvoiceOCRAuthenticationError: On 401.
            InvoiceOCRRateLimitError: On 429.
            InvoiceOCRTimeoutError: On timeout.
            InvoiceOCRAPIError: On other HTTP errors.
            InvoiceOCRMalformedResponseError: On invalid JSON response.
        """
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                files = {
                    "file": (file_name, file_bytes, self._get_mime_type(file_type))
                }
                data = request_params.model_dump(exclude_none=True)

                response = await self._client.post(
                    "/ocr/process",
                    files=files,
                    data=data,
                )

                if response.status_code == 401:
                    raise InvoiceOCRAuthenticationError("Invalid API key")
                elif response.status_code == 429:
                    raise InvoiceOCRRateLimitError("Rate limit exceeded")
                elif response.status_code >= 500:
                    raise InvoiceOCRAPIError(
                        f"Server error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )
                elif response.status_code >= 400:
                    raise InvoiceOCRAPIError(
                        f"Client error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )

                try:
                    return response.json()
                except Exception as e:
                    raise InvoiceOCRMalformedResponseError(
                        f"Failed to parse JSON response: {e}"
                    )

            except httpx.TimeoutException as e:
                last_exception = InvoiceOCRTimeoutError(
                    f"Request timed out after {self.timeout}s"
                )
                logger.warning(f"Attempt {attempt + 1} timed out: {e}")
            except httpx.RequestError as e:
                last_exception = InvoiceOCRError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
            except (InvoiceOCRAuthenticationError, InvoiceOCRRateLimitError):
                raise
            except InvoiceOCRAPIError:
                raise

            if attempt < self.max_retries:
                import asyncio
                await asyncio.sleep(2 ** attempt)

        raise last_exception or InvoiceOCRError("Max retries exceeded")

    def _get_mime_type(self, file_type: str) -> str:
        """Get MIME type for file extension."""
        mime_types = {
            "pdf": "application/pdf",
            "jpeg": "image/jpeg",
            "jpg": "image/jpeg",
            "png": "image/png",
            "tiff": "image/tiff",
            "bmp": "image/bmp",
        }
        return mime_types.get(file_type, "application/octet-stream")

    def _normalize_response(
        self,
        response_data: Dict[str, Any],
        file_name: str,
        file_type: str,
        processing_time_ms: float,
    ) -> InvoiceOCRResult:
        """
        Normalize Sarvam OCR response to standard format.

        IMPORTANT: Response schema is NOT confirmed. This normalization
        assumes a placeholder response structure and MUST be updated
        when the actual Sarvam OCR API contract is available.

        Args:
            response_data: Raw API response.
            file_name: Original file name.
            file_type: File type extension.
            processing_time_ms: Total processing time.

        Returns:
            Normalized InvoiceOCRResult.

        Raises:
            InvoiceOCRMalformedResponseError: If response structure is unexpected.
        """
        try:
            response = InvoiceOCRResponse(**response_data)
        except ValidationError as e:
            raise InvoiceOCRMalformedResponseError(f"Response validation failed: {e}")

        pages = []
        all_text_parts = []

        for i, page_data in enumerate(response.pages):
            lines = []
            page_text_parts = []

            for line_data in page_data.get("lines", []):
                words = []
                for word_data in line_data.get("words", []):
                    bbox = BoundingBox(
                        x=word_data["bbox"]["x"],
                        y=word_data["bbox"]["y"],
                        width=word_data["bbox"]["width"],
                        height=word_data["bbox"]["height"],
                    )
                    words.append(OCRWord(
                        text=word_data["text"],
                        confidence=word_data["confidence"],
                        bbox=bbox,
                    ))

                line_bbox = BoundingBox(
                    x=line_data["bbox"]["x"],
                    y=line_data["bbox"]["y"],
                    width=line_data["bbox"]["width"],
                    height=line_data["bbox"]["height"],
                )
                lines.append(OCRLine(
                    text=line_data["text"],
                    confidence=line_data["confidence"],
                    bbox=line_bbox,
                    words=words,
                ))
                page_text_parts.append(line_data["text"])

            page_text = "\n".join(page_text_parts)
            all_text_parts.append(page_text)

            pages.append(OCRPage(
                page_number=i + 1,
                width=page_data.get("width", 0),
                height=page_data.get("height", 0),
                lines=lines,
                raw_text=page_text,
            ))

        return InvoiceOCRResult(
            file_name=file_name,
            file_type=file_type,
            page_count=len(pages),
            pages=pages,
            full_text="\n\n".join(all_text_parts),
            processing_time_ms=processing_time_ms,
        )

    async def process_invoice(
        self,
        file_path: str,
        language: str = "en",
        enable_tables: bool = True,
        enable_key_value: bool = True,
        invoice_mode: bool = True,
    ) -> InvoiceOCRResult:
        """
        Process an invoice image/PDF through Sarvam OCR.

        Args:
            file_path: Path to invoice file (PDF, JPEG, PNG, etc.).
            language: Primary language code (default: "en").
            enable_tables: Extract table structures (default: True).
            enable_key_value: Extract key-value pairs (default: True).
            invoice_mode: Optimize for invoice-specific fields (default: True).

        Returns:
            InvoiceOCRResult with normalized OCR output.

        Raises:
            InvoiceOCRFileError: If file is invalid.
            InvoiceOCRFileTypeError: If file type is not supported.
            InvoiceOCRAuthenticationError: On 401.
            InvoiceOCRRateLimitError: On 429.
            InvoiceOCRTimeoutError: On timeout.
            InvoiceOCRAPIError: On other HTTP errors.
            InvoiceOCRMalformedResponseError: On invalid response.
        """
        import time
        start_time = time.perf_counter()

        validated_path = self._validate_file(file_path)
        file_type = self._validate_file_type(validated_path)
        file_bytes = self._read_file_bytes(validated_path)

        request_params = InvoiceOCRRequest(
            language=language,
            enable_tables=enable_tables,
            enable_key_value=enable_key_value,
            invoice_mode=invoice_mode,
        )

        logger.info(f"Processing invoice: {file_path} ({file_type.value})")

        response_data = await self._make_ocr_request(
            file_bytes=file_bytes,
            file_name=validated_path.name,
            file_type=file_type.value,
            request_params=request_params,
        )

        processing_time_ms = (time.perf_counter() - start_time) * 1000

        result = self._normalize_response(
            response_data=response_data,
            file_name=validated_path.name,
            file_type=file_type.value,
            processing_time_ms=processing_time_ms,
        )

        logger.info(
            f"Invoice OCR completed: {result.page_count} pages, "
            f"{len(result.full_text)} chars, {processing_time_ms:.0f}ms"
        )

        return result

    async def process_invoice_bytes(
        self,
        file_bytes: bytes,
        file_name: str,
        file_type: str,
        language: str = "en",
        enable_tables: bool = True,
        enable_key_value: bool = True,
        invoice_mode: bool = True,
    ) -> InvoiceOCRResult:
        """
        Process invoice from bytes (for in-memory files).

        Args:
            file_bytes: File contents as bytes.
            file_name: Original file name (used for type detection).
            file_type: File type extension (e.g., "pdf", "png").
            language: Primary language code.
            enable_tables: Extract table structures.
            enable_key_value: Extract key-value pairs.
            invoice_mode: Optimize for invoice fields.

        Returns:
            InvoiceOCRResult with normalized OCR output.
        """
        import time
        start_time = time.perf_counter()

        validated_type = SupportedFileType.from_extension(file_type)
        request_params = InvoiceOCRRequest(
            language=language,
            enable_tables=enable_tables,
            enable_key_value=enable_key_value,
            invoice_mode=invoice_mode,
        )

        logger.info(f"Processing invoice from bytes: {file_name} ({validated_type.value})")

        response_data = await self._make_ocr_request(
            file_bytes=file_bytes,
            file_name=file_name,
            file_type=validated_type.value,
            request_params=request_params,
        )

        processing_time_ms = (time.perf_counter() - start_time) * 1000

        return self._normalize_response(
            response_data=response_data,
            file_name=file_name,
            file_type=validated_type.value,
            processing_time_ms=processing_time_ms,
        )


def create_client() -> InvoiceOCRClient:
    """
    Factory function to create an InvoiceOCRClient from environment variables.

    Returns:
        Configured InvoiceOCRClient instance.

    Raises:
        ValueError: If SARVAM_OCR_API_KEY is not set.
    """
    return InvoiceOCRClient()


def sync_process_invoice(
    file_path: str,
    **kwargs,
) -> InvoiceOCRResult:
    """
    Synchronous wrapper for process_invoice().

    Note: Creates a new client for each call. For multiple calls, use
    the async client directly to reuse connections.

    Example:
        result = sync_process_invoice("invoice.pdf")
        print(result.full_text)
    """
    import asyncio

    async def _run():
        async with create_client() as client:
            return await client.process_invoice(file_path, **kwargs)

    return asyncio.run(_run())