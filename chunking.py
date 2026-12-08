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

from ocr.invoice_ocr import InvoiceOCRResult, OCRPage, OCRLine, OCRWord, BoundingBox
from ocr.field_extraction import ExtractedInvoice, ExtractedField, InvoiceItem, Party, ExtractionStatus
from sarvam.client import SarvamClient, create_client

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


# =============================================================================
# FILE: ocr/preprocessing.py
# =============================================================================
"""
Invoice document preprocessing for OCR preparation.

This module prepares invoice documents (images/PDFs) before OCR processing.
Operations are minimal, deterministic, and preserve all invoice information.

No OCR is performed here. No Tesseract. No external services.
"""

import io
import os
import logging
from typing import Optional, Tuple, BinaryIO
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, ImageFilter
import fitz

logger = logging.getLogger(__name__)


class PreprocessingError(Exception):
    """Base exception for preprocessing errors."""
    pass


class InvalidFileError(PreprocessingError):
    """Raised when file is invalid or corrupted."""
    pass


class UnsupportedFormatError(PreprocessingError):
    """Raised when file format is not supported."""
    pass


class ImageQualityError(PreprocessingError):
    """Raised when image quality is too low for reliable OCR."""
    pass


class SupportedFormat(str, Enum):
    """Supported input formats."""
    PDF = "pdf"
    JPEG = "jpeg"
    JPG = "jpg"
    PNG = "png"
    TIFF = "tiff"
    BMP = "bmp"

    @classmethod
    def from_extension(cls, ext: str) -> "SupportedFormat":
        ext = ext.lower().lstrip(".")
        try:
            return cls(ext)
        except ValueError:
            raise UnsupportedFormatError(
                f"Unsupported format: '{ext}'. Supported: {[f.value for f in cls]}"
            )

    @classmethod
    def is_image(cls, fmt: "SupportedFormat") -> bool:
        return fmt in (cls.JPEG, cls.JPG, cls.PNG, cls.TIFF, cls.BMP)

    @classmethod
    def is_pdf(cls, fmt: "SupportedFormat") -> bool:
        return fmt == cls.PDF


@dataclass
class PreprocessingResult:
    """Result of preprocessing operation."""
    file_bytes: bytes
    file_name: str
    file_type: str
    original_size: Tuple[int, int]
    processed_size: Tuple[int, int]
    pages_processed: int
    operations_applied: list[str]

    def to_dict(self) -> dict:
        return {
            "file_name": self.file_name,
            "file_type": self.file_type,
            "original_size": self.original_size,
            "processed_size": self.processed_size,
            "pages_processed": self.pages_processed,
            "operations_applied": self.operations_applied,
        }


@dataclass
class QualityMetrics:
    """Image quality assessment metrics."""
    width: int
    height: int
    dpi: Tuple[int, int]
    is_grayscale: bool
    mean_brightness: float
    contrast_std: float
    blur_score: float
    has_text_regions: bool

    def passes_minimum_quality(self) -> bool:
        """Check if image meets minimum OCR quality thresholds."""
        if self.width < 100 or self.height < 100:
            return False
        if self.mean_brightness < 5 or self.mean_brightness > 255:
            return False
        if self.contrast_std < 3:
            return False
        if self.blur_score > 5000:
            return False
        return True


class InvoicePreprocessor:
    """
    Preprocess invoice documents for OCR.

    Operations (applied only when needed):
    - Format validation
    - PDF to image conversion (first page or all pages)
    - EXIF orientation correction
    - Safe resizing (max 4000px on longest side, min 1000px)
    - Grayscale conversion for color images
    - Mild noise reduction (only for noisy scans)
    - Contrast normalization (only for low-contrast)

    All operations are deterministic and preserve invoice content.
    """

    MAX_DIMENSION = 4000
    MIN_DIMENSION = 1000
    TARGET_DPI = 300
    MAX_PAGES = 10
    BLUR_THRESHOLD = 50
    CONTRAST_THRESHOLD = 25
    NOISE_THRESHOLD = 30

    def __init__(
        self,
        max_dimension: int = MAX_DIMENSION,
        min_dimension: int = MIN_DIMENSION,
        target_dpi: int = TARGET_DPI,
        max_pages: int = MAX_PAGES,
        apply_noise_reduction: bool = True,
        apply_contrast_normalization: bool = True,
    ):
        """
        Initialize preprocessor with configuration.

        Args:
            max_dimension: Maximum pixel dimension (prevents huge files).
            min_dimension: Minimum pixel dimension (ensures readability).
            target_dpi: Target DPI for PDF rasterization.
            max_pages: Maximum pages to process from PDF.
            apply_noise_reduction: Whether to apply mild denoising.
            apply_contrast_normalization: Whether to normalize low contrast.
        """
        self.max_dimension = max_dimension
        self.min_dimension = min_dimension
        self.target_dpi = target_dpi
        self.max_pages = max_pages
        self.apply_noise_reduction = apply_noise_reduction
        self.apply_contrast_normalization = apply_contrast_normalization

    def process_file(self, file_path: str) -> PreprocessingResult:
        """
        Process invoice file from disk.

        Args:
            file_path: Path to invoice file.

        Returns:
            PreprocessingResult with processed bytes ready for OCR.

        Raises:
            InvalidFileError: If file doesn't exist or is corrupted.
            UnsupportedFormatError: If format not supported.
            ImageQualityError: If quality too low after preprocessing.
        """
        path = Path(file_path)
        if not path.exists():
            raise InvalidFileError(f"File not found: {file_path}")
        if not path.is_file():
            raise InvalidFileError(f"Not a file: {file_path}")

        file_bytes = path.read_bytes()
        if len(file_bytes) == 0:
            raise InvalidFileError("File is empty")

        return self.process_bytes(file_bytes, path.name)

    def process_bytes(self, file_bytes: bytes, file_name: str) -> PreprocessingResult:
        """
        Process invoice from bytes.

        Args:
            file_bytes: Raw file contents.
            file_name: Original filename (used for format detection).

        Returns:
            PreprocessingResult with processed bytes ready for OCR.
        """
        file_type = SupportedFormat.from_extension(Path(file_name).suffix)

        if SupportedFormat.is_pdf(file_type):
            return self._process_pdf(file_bytes, file_name)
        else:
            return self._process_image(file_bytes, file_name, file_type)

    def _process_pdf(self, file_bytes: bytes, file_name: str) -> PreprocessingResult:
        """Convert PDF to image(s) for OCR."""
        operations = ["pdf_rasterize"]

        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception as e:
            raise InvalidFileError(f"Invalid PDF: {e}")

        if doc.page_count == 0:
            doc.close()
            raise InvalidFileError("PDF has no pages")

        page_count = min(doc.page_count, self.max_pages)
        processed_images = []
        original_sizes = []

        for page_num in range(page_count):
            page = doc[page_num]
            mat = fitz.Matrix(self.target_dpi / 72, self.target_dpi / 72)
            pix = page.get_pixmap(matrix=mat, alpha=False)

            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            original_sizes.append((img.width, img.height))

            processed_img, ops = self._process_pil_image(img)
            operations.extend(ops)
            processed_images.append(processed_img)

        doc.close()

        if not processed_images:
            raise InvalidFileError("No pages could be processed")

        if len(processed_images) == 1:
            output_bytes = self._image_to_bytes(processed_images[0], "PNG")
            processed_size = processed_images[0].size
        else:
            output_bytes = self._images_to_pdf_bytes(processed_images)
            processed_size = processed_images[0].size

        return PreprocessingResult(
            file_bytes=output_bytes,
            file_name=file_name,
            file_type="pdf" if len(processed_images) > 1 else "png",
            original_size=original_sizes[0],
            processed_size=processed_size,
            pages_processed=page_count,
            operations_applied=list(dict.fromkeys(operations)),
        )

    def _process_image(
        self, file_bytes: bytes, file_name: str, file_type: SupportedFormat
    ) -> PreprocessingResult:
        """Process single image file."""
        try:
            img = Image.open(io.BytesIO(file_bytes))
            img.load()
        except Exception as e:
            raise InvalidFileError(f"Invalid image: {e}")

        original_size = img.size
        processed_img, operations = self._process_pil_image(img)
        output_bytes = self._image_to_bytes(processed_img, "PNG")

        return PreprocessingResult(
            file_bytes=output_bytes,
            file_name=file_name,
            file_type="png",
            original_size=original_size,
            processed_size=processed_img.size,
            pages_processed=1,
            operations_applied=operations,
        )

    def _process_pil_image(self, img: Image.Image) -> Tuple[Image.Image, list[str]]:
        """Apply preprocessing operations to PIL image."""
        operations = []
        original_size = img.size

        img = self._correct_orientation(img)
        if img.size != original_size:
            operations.append("orientation_corrected")

        img = self._ensure_rgb(img)
        if img.mode != "RGB":
            operations.append("color_space_normalized")

        img = self._safe_resize(img)
        if img.size != original_size:
            operations.append("resized")

        quality = self._assess_quality(img)

        if self.apply_noise_reduction and quality.blur_score > self.BLUR_THRESHOLD:
            img = self._reduce_noise(img)
            operations.append("noise_reduced")

        if self.apply_contrast_normalization and quality.contrast_std < self.CONTRAST_THRESHOLD:
            img = self._normalize_contrast(img)
            operations.append("contrast_normalized")

        if not quality.is_grayscale:
            img = self._to_grayscale(img)
            operations.append("grayscale_converted")

        if not quality.passes_minimum_quality():
            raise ImageQualityError(
                f"Image quality too low after preprocessing: "
                f"size={quality.width}x{quality.height}, "
                f"brightness={quality.mean_brightness:.1f}, "
                f"contrast={quality.contrast_std:.1f}, "
                f"blur={quality.blur_score:.1f}"
            )

        return img, operations

    def _correct_orientation(self, img: Image.Image) -> Image.Image:
        """Correct EXIF orientation if present."""
        try:
            return ImageOps.exif_transpose(img)
        except Exception:
            return img

    def _ensure_rgb(self, img: Image.Image) -> Image.Image:
        """Ensure image is in RGB mode."""
        if img.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
            return background
        elif img.mode != "RGB":
            return img.convert("RGB")
        return img

    def _safe_resize(self, img: Image.Image) -> Image.Image:
        """Resize image within min/max bounds, preserving aspect ratio."""
        width, height = img.size
        max_dim = max(width, height)
        min_dim = min(width, height)

        if max_dim <= self.max_dimension and min_dim >= self.min_dimension:
            return img

        if max_dim > self.max_dimension:
            scale = self.max_dimension / max_dim
        elif min_dim < self.min_dimension:
            scale = self.min_dimension / min_dim
        else:
            return img

        new_width = int(width * scale)
        new_height = int(height * scale)

        return img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    def _to_grayscale(self, img: Image.Image) -> Image.Image:
        """Convert to grayscale using luminance formula."""
        return img.convert("L")

    def _reduce_noise(self, img: Image.Image) -> Image.Image:
        """Apply mild noise reduction using median filter."""
        return img.filter(ImageFilter.MedianFilter(size=3))

    def _normalize_contrast(self, img: Image.Image) -> Image.Image:
        """Normalize contrast using autocontrast (preserves relative values)."""
        return ImageOps.autocontrast(img, cutoff=1)

    def _assess_quality(self, img: Image.Image) -> QualityMetrics:
        """Assess image quality metrics."""
        gray = img.convert("L") if img.mode != "L" else img
        pixels = list(gray.getdata())
        width, height = img.size

        mean_brightness = sum(pixels) / len(pixels)
        variance = sum((p - mean_brightness) ** 2 for p in pixels) / len(pixels)
        contrast_std = variance ** 0.5

        blur_score = self._estimate_blur(gray)

        dpi = (self.target_dpi, self.target_dpi)
        try:
            dpi = img.info.get("dpi", (self.target_dpi, self.target_dpi))
        except Exception:
            pass

        has_text = self._detect_text_regions(gray)

        return QualityMetrics(
            width=width,
            height=height,
            dpi=dpi,
            is_grayscale=(img.mode == "L"),
            mean_brightness=mean_brightness,
            contrast_std=contrast_std,
            blur_score=blur_score,
            has_text_regions=has_text,
        )

    def _estimate_blur(self, img: Image.Image) -> float:
        """Estimate blur using Laplacian variance."""
        arr = np.array(img, dtype=np.float32)
        laplacian = np.abs(
            np.roll(arr, 1, axis=0) + np.roll(arr, -1, axis=0) +
            np.roll(arr, 1, axis=1) + np.roll(arr, -1, axis=1) -
            4 * arr
        )
        return float(np.var(laplacian))

    def _detect_text_regions(self, img: Image.Image) -> bool:
        """Heuristic: check for text-like horizontal edge density."""
        arr = np.array(img, dtype=np.float32)
        edges_h = np.abs(np.roll(arr, -1, axis=1) - arr)
        edges_v = np.abs(np.roll(arr, -1, axis=0) - arr)
        horizontal_density = np.mean(edges_h > 30)
        return horizontal_density > 0.05

    def _image_to_bytes(self, img: Image.Image, format: str) -> bytes:
        """Convert PIL image to bytes."""
        buf = io.BytesIO()
        img.save(buf, format=format, optimize=True)
        return buf.getvalue()

    def _images_to_pdf_bytes(self, images: list[Image.Image]) -> bytes:
        """Combine multiple images into a single PDF."""
        buf = io.BytesIO()
        if images:
            images[0].save(
                buf, format="PDF", save_all=True,
                append_images=images[1:], resolution=self.target_dpi
            )
        return buf.getvalue()


def preprocess_invoice(file_path: str, **kwargs) -> PreprocessingResult:
    """
    Convenience function to preprocess an invoice file.

    Args:
        file_path: Path to invoice file.
        **kwargs: Passed to InvoicePreprocessor constructor.

    Returns:
        PreprocessingResult with processed bytes.
    """
    preprocessor = InvoicePreprocessor(**kwargs)
    return preprocessor.process_file(file_path)


def preprocess_invoice_bytes(file_bytes: bytes, file_name: str, **kwargs) -> PreprocessingResult:
    """
    Convenience function to preprocess invoice from bytes.

    Args:
        file_bytes: Raw file contents.
        file_name: Original filename.
        **kwargs: Passed to InvoicePreprocessor constructor.

    Returns:
        PreprocessingResult with processed bytes.
    """
    preprocessor = InvoicePreprocessor(**kwargs)
    return preprocessor.process_bytes(file_bytes, file_name)


# =============================================================================
# FILE: ocr/text_extraction.py
# =============================================================================
"""
Text extraction from raw OCR output.

Converts structured OCR results (InvoiceOCRResult) into clean, normalized text
suitable for downstream field extraction. No business logic or field extraction.
"""

import logging
import re
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class TextExtractionError(Exception):
    """Base exception for text extraction errors."""
    pass


class MalformedOCRResultError(TextExtractionError):
    """Raised when OCR result structure is invalid."""
    pass


@dataclass
class ExtractedText:
    """Clean text output from OCR result."""
    full_text: str
    pages: List[str]
    lines: List[str]
    word_count: int
    line_count: int
    page_count: int
    avg_confidence: float
    low_confidence_regions: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "full_text": self.full_text,
            "pages": self.pages,
            "lines": self.lines,
            "word_count": self.word_count,
            "line_count": self.line_count,
            "page_count": self.page_count,
            "avg_confidence": self.avg_confidence,
            "low_confidence_regions": self.low_confidence_regions,
        }


class TextExtractor:
    """
    Extract clean text from OCR results.

    Operations:
    - Join words into lines preserving reading order
    - Join lines into pages with appropriate spacing
    - Filter noise (very low confidence, single chars, artifacts)
    - Normalize whitespace
    - Track confidence metrics
    - Identify low-confidence regions for review
    """

    MIN_WORD_CONFIDENCE = 0.3
    MIN_LINE_CONFIDENCE = 0.4
    MIN_WORD_LENGTH = 1
    NOISE_PATTERNS = [
        r"^[^\w\s]{1,2}$",  # Single punctuation
        r"^[\|\\\/]{1,3}$",  # Line drawing artifacts
        r"^[\.\,\;\:\!\?]{2,}$",  # Repeated punctuation
    ]

    def __init__(
        self,
        min_word_confidence: float = MIN_WORD_CONFIDENCE,
        min_line_confidence: float = MIN_LINE_CONFIDENCE,
        min_word_length: int = MIN_WORD_LENGTH,
        preserve_layout: bool = True,
        join_hyphenated: bool = True,
    ):
        """
        Initialize text extractor.

        Args:
            min_word_confidence: Minimum word confidence to include (0-1).
            min_line_confidence: Minimum line confidence to include (0-1).
            min_word_length: Minimum word length to include.
            preserve_layout: Whether to preserve page/line structure.
            join_hyphenated: Join words split across lines with hyphen.
        """
        self.min_word_confidence = min_word_confidence
        self.min_line_confidence = min_line_confidence
        self.min_word_length = min_word_length
        self.preserve_layout = preserve_layout
        self.join_hyphenated = join_hyphenated
        self._noise_regex = [re.compile(p) for p in self.NOISE_PATTERNS]

    def extract(self, ocr_result: InvoiceOCRResult) -> ExtractedText:
        """
        Extract clean text from OCR result.

        Args:
            ocr_result: Normalized OCR result from InvoiceOCRClient.

        Returns:
            ExtractedText with cleaned text and metadata.

        Raises:
            MalformedOCRResultError: If OCR result structure is invalid.
        """
        if not ocr_result or not ocr_result.pages:
            raise MalformedOCRResultError("OCR result has no pages")

        all_pages_text = []
        all_lines = []
        all_words = []
        low_confidence_regions = []
        total_confidence = 0.0
        confidence_count = 0

        for page in ocr_result.pages:
            page_text, page_lines, page_words, page_low_conf = self._process_page(page)
            all_pages_text.append(page_text)
            all_lines.extend(page_lines)
            all_words.extend(page_words)
            low_confidence_regions.extend(page_low_conf)

            for word in page_words:
                total_confidence += word.get("confidence", 0)
                confidence_count += 1

        avg_confidence = total_confidence / confidence_count if confidence_count > 0 else 0.0

        full_text = "\n\n".join(all_pages_text) if self.preserve_layout else " ".join(all_pages_text)

        return ExtractedText(
            full_text=full_text,
            pages=all_pages_text,
            lines=all_lines,
            word_count=len(all_words),
            line_count=len(all_lines),
            page_count=len(ocr_result.pages),
            avg_confidence=avg_confidence,
            low_confidence_regions=low_confidence_regions,
        )

    def _process_page(self, page: OCRPage) -> tuple[str, List[str], List[Dict], List[Dict]]:
        """Process a single page into clean text."""
        if not page.lines:
            return "", [], [], []

        lines_text = []
        all_words = []
        low_conf_regions = []
        line_buffer = []

        for line in page.lines:
            line_text, words, line_low_conf = self._process_line(line, page.page_number)
            if line_text:
                lines_text.append(line_text)
                line_buffer.append(line_text)
            all_words.extend(words)
            low_conf_regions.extend(line_low_conf)

        page_text = "\n".join(lines_text) if lines_text else ""

        return page_text, line_buffer, all_words, low_conf_regions

    def _process_line(self, line: OCRLine, page_num: int) -> tuple[str, List[Dict], List[Dict]]:
        """Process a single line into clean text."""
        if not line.words:
            return "", [], []

        if line.confidence < self.min_line_confidence:
            return "", [], [{
                "page": page_num,
                "bbox": line.bbox.to_dict() if line.bbox else {},
                "text": line.text[:50],
                "confidence": line.confidence,
                "reason": "line_confidence_below_threshold",
            }]

        words_text = []
        words_data = []
        low_conf_words = []

        for word in line.words:
            word_text, word_data, is_low = self._process_word(word, page_num, line)
            if word_text:
                words_text.append(word_text)
            if word_data:
                words_data.append(word_data)
            if is_low:
                low_conf_words.append(is_low)

        if not words_text:
            return "", [], low_conf_words

        line_text = " ".join(words_text)
        line_text = self._clean_line(line_text)

        if self.join_hyphenated and line_text.endswith("-"):
            line_text = line_text[:-1] + " "

        return line_text, words_data, low_conf_words

    def _process_word(self, word: OCRWord, page_num: int, line: OCRLine) -> tuple[str, Optional[Dict], Optional[Dict]]:
        """Process a single word."""
        text = word.text.strip() if word.text else ""
        confidence = word.confidence if word.confidence else 0.0

        if not text:
            return "", None, None

        if len(text) < self.min_word_length:
            return "", None, None

        if confidence < self.min_word_confidence:
            return "", None, {
                "page": page_num,
                "bbox": word.bbox.to_dict() if word.bbox else {},
                "text": text,
                "confidence": confidence,
                "reason": "word_confidence_below_threshold",
            }

        if any(rx.match(text) for rx in self._noise_regex):
            return "", None, {
                "page": page_num,
                "bbox": word.bbox.to_dict() if word.bbox else {},
                "text": text,
                "confidence": confidence,
                "reason": "noise_pattern",
            }

        word_data = {
            "text": text,
            "confidence": confidence,
            "bbox": word.bbox.to_dict() if word.bbox else {},
            "page": page_num,
        }

        return text, word_data, None

    def _clean_line(self, line: str) -> str:
        """Clean a line of text."""
        line = re.sub(r"\s+", " ", line)
        line = line.strip()
        line = re.sub(r"[ \t]{2,}", " ", line)
        return line

    def extract_simple(self, ocr_result: InvoiceOCRResult) -> str:
        """
        Simple extraction returning only full text.

        Args:
            ocr_result: Normalized OCR result.

        Returns:
            Clean full text string.
        """
        extracted = self.extract(ocr_result)
        return extracted.full_text


def extract_text(ocr_result: InvoiceOCRResult, **kwargs) -> ExtractedText:
    """
    Convenience function to extract text from OCR result.

    Args:
        ocr_result: Normalized OCR result from InvoiceOCRClient.
        **kwargs: Passed to TextExtractor constructor.

    Returns:
        ExtractedText with cleaned text and metadata.
    """
    extractor = TextExtractor(**kwargs)
    return extractor.extract(ocr_result)


def extract_text_simple(ocr_result: InvoiceOCRResult, **kwargs) -> str:
    """
    Convenience function to extract simple full text.

    Args:
        ocr_result: Normalized OCR result.
        **kwargs: Passed to TextExtractor constructor.

    Returns:
        Clean full text string.
    """
    extractor = TextExtractor(**kwargs)
    return extractor.extract_simple(ocr_result)


# =============================================================================
# FILE: ocr/field_extraction.py
# =============================================================================
"""
Field extraction from OCR text.

Extracts structured invoice fields from clean OCR text using deterministic
parsing where reliable, and Sarvam LLM for ambiguous interpretation.

Never invents missing fields. Represents uncertainty explicitly.
"""

import logging
import re
import json
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class FieldExtractionError(Exception):
    """Base exception for field extraction errors."""
    pass


class FieldNotFoundError(FieldExtractionError):
    """Raised when a required field cannot be extracted."""
    pass


class AmbiguousFieldError(FieldExtractionError):
    """Raised when a field has multiple possible values."""
    def __init__(self, field_name: str, candidates: List[str]):
        super().__init__(f"Ambiguous {field_name}: {candidates}")
        self.field_name = field_name
        self.candidates = candidates


class ExtractionStatus(str, Enum):
    """Status of field extraction."""
    EXTRACTED = "extracted"
    PARTIAL = "partial"
    NOT_FOUND = "not_found"
    AMBIGUOUS = "ambiguous"
    LOW_CONFIDENCE = "low_confidence"


@dataclass
class ExtractedField:
    """A single extracted field with metadata."""
    value: Any
    status: ExtractionStatus
    confidence: float
    source: str
    raw_match: Optional[str] = None
    alternatives: List[Any] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "value": self.value,
            "status": self.status.value,
            "confidence": self.confidence,
            "source": self.source,
            "raw_match": self.raw_match,
            "alternatives": self.alternatives,
            "notes": self.notes,
        }


@dataclass
class InvoiceItem:
    """Single line item from invoice."""
    description: str
    quantity: Optional[float] = None
    unit: Optional[str] = None
    unit_price: Optional[float] = None
    total_price: Optional[float] = None
    tax_rate: Optional[float] = None
    tax_amount: Optional[float] = None
    hsnsac: Optional[str] = None
    status: ExtractionStatus = ExtractionStatus.NOT_FOUND
    confidence: float = 0.0
    raw_text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "description": self.description,
            "quantity": self.quantity,
            "unit": self.unit,
            "unit_price": self.unit_price,
            "total_price": self.total_price,
            "tax_rate": self.tax_rate,
            "tax_amount": self.tax_amount,
            "hsnsac": self.hsnsac,
            "status": self.status.value,
            "confidence": self.confidence,
            "raw_text": self.raw_text,
        }


@dataclass
class Party:
    """Supplier or buyer party information."""
    name: Optional[str] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    pan: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: ExtractionStatus = ExtractionStatus.NOT_FOUND
    confidence: float = 0.0
    raw_text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "address": self.address,
            "gstin": self.gstin,
            "pan": self.pan,
            "phone": self.phone,
            "email": self.email,
            "status": self.status.value,
            "confidence": self.confidence,
            "raw_text": self.raw_text,
        }


@dataclass
class ExtractedInvoice:
    """Complete extracted invoice with all fields."""
    invoice_number: ExtractedField
    invoice_date: ExtractedField
    due_date: ExtractedField
    supplier: Party
    buyer: Party
    items: List[InvoiceItem]
    subtotal: ExtractedField
    tax_total: ExtractedField
    total_amount: ExtractedField
    currency: ExtractedField
    payment_terms: ExtractedField
    notes: ExtractedField
    raw_text: str
    extraction_metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "invoice_number": self.invoice_number.to_dict(),
            "invoice_date": self.invoice_date.to_dict(),
            "due_date": self.due_date.to_dict(),
            "supplier": self.supplier.to_dict(),
            "buyer": self.buyer.to_dict(),
            "items": [item.to_dict() for item in self.items],
            "subtotal": self.subtotal.to_dict(),
            "tax_total": self.tax_total.to_dict(),
            "total_amount": self.total_amount.to_dict(),
            "currency": self.currency.to_dict(),
            "payment_terms": self.payment_terms.to_dict(),
            "notes": self.notes.to_dict(),
            "raw_text": self.raw_text,
            "extraction_metadata": self.extraction_metadata,
        }

    def get_summary(self) -> Dict[str, Any]:
        """Get summary with only values (for quick inspection)."""
        return {
            "invoice_number": self.invoice_number.value,
            "invoice_date": self.invoice_date.value,
            "supplier_name": self.supplier.name,
            "buyer_name": self.buyer.name,
            "item_count": len(self.items),
            "subtotal": self.subtotal.value,
            "tax_total": self.tax_total.value,
            "total_amount": self.total_amount.value,
            "currency": self.currency.value,
        }


class FieldExtractor:
    """
    Extract structured invoice fields from OCR text.

    Uses deterministic parsing (regex, patterns) for reliable fields.
    Uses Sarvam LLM for ambiguous fields requiring interpretation.
    """

    INVOICE_NUMBER_PATTERNS = [
        r"(?:invoice|bill|receipt)\s*(?:no|number|#)\s*[:\-]?\s*([A-Z0-9\-\/]{4,})",
        r"\b(?:inv|bill)\s*(?:no|number|#)\s*[:\-]?\s*([A-Z0-9\-\/]{4,})",
        r"^([A-Z]{2,}\-\d{4,})",
    ]

    DATE_PATTERNS = [
        r"(?:date|dated)\s*[:\-]?\s*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4})",
        r"(?:invoice|bill)\s*date\s*[:\-]?\s*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4})",
        r"(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{4})",
    ]

    GSTIN_PATTERN = r"([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1})"
    PAN_PATTERN = r"([A-Z]{5}[0-9]{4}[A-Z]{1})"
    AMOUNT_PATTERN = r"(?:Rs\.?|INR|₹)\s*([\d,]+\.?\d*)"
    QUANTITY_PATTERN = r"(\d+(?:\.\d+)?)\s*(?:pcs|nos|kg|g|m|cm|mm|l|ml|units?)"

    def __init__(
        self,
        sarvam_client: Optional[SarvamClient] = None,
        use_llm_for_ambiguous: bool = True,
        llm_temperature: float = 0.1,
    ):
        """
        Initialize field extractor.

        Args:
            sarvam_client: Optional SarvamClient instance. Creates one if not provided.
            use_llm_for_ambiguous: Whether to use LLM for ambiguous fields.
            llm_temperature: Temperature for LLM calls (low for deterministic).
        """
        self.sarvam_client = sarvam_client
        self.use_llm_for_ambiguous = use_llm_for_ambiguous
        self.llm_temperature = llm_temperature
        self._llm_cache: Dict[str, str] = {}

    async def _get_llm_client(self) -> SarvamClient:
        """Get or create Sarvam client."""
        if self.sarvam_client:
            return self.sarvam_client
        return create_client()

    async def _llm_extract(self, prompt: str, system_instruction: str) -> str:
        """Call Sarvam LLM for extraction."""
        if prompt in self._llm_cache:
            return self._llm_cache[prompt]

        client = await self._get_llm_client()
        try:
            response = await client.chat(
                user_message=prompt,
                system_instruction=system_instruction,
                temperature=self.llm_temperature,
                max_tokens=1000,
            )
            self._llm_cache[prompt] = response
            return response
        except Exception as e:
            logger.warning(f"LLM extraction failed: {e}")
            return ""

    def _try_patterns(self, text: str, patterns: List[str], flags: int = re.IGNORECASE | re.MULTILINE) -> List[str]:
        """Try multiple regex patterns, return all matches."""
        matches = []
        for pattern in patterns:
            found = re.findall(pattern, text, flags)
            if not found:
                continue
            if isinstance(found[0], tuple):
                matches.extend([f[0] for f in found])
            else:
                matches.extend(found)
        return list(dict.fromkeys(matches))

    def _parse_date(self, date_str: str) -> Optional[str]:
        """Parse date string to ISO format."""
        for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%Y-%m-%d"]:
            try:
                return datetime.strptime(date_str.strip(), fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return None

    def _parse_amount(self, amount_str: str) -> Optional[float]:
        """Parse amount string to float."""
        try:
            cleaned = amount_str.replace(",", "").replace("₹", "").replace("Rs", "").replace("INR", "").strip()
            val = float(cleaned)
            if "." not in cleaned and val < 1000:
                return None
            return val
        except ValueError:
            return None

    def extract_invoice_number(self, text: str) -> ExtractedField:
        """Extract invoice number using patterns."""
        matches = self._try_patterns(text, self.INVOICE_NUMBER_PATTERNS)
        if matches:
            return ExtractedField(
                value=matches[0].strip(),
                status=ExtractionStatus.EXTRACTED,
                confidence=0.9,
                source="regex",
                raw_match=matches[0],
                alternatives=matches[1:] if len(matches) > 1 else [],
            )
        return ExtractedField(
            value=None,
            status=ExtractionStatus.NOT_FOUND,
            confidence=0.0,
            source="regex",
            notes="No invoice number pattern matched",
        )

    def extract_date(self, text: str, field_name: str = "invoice_date") -> ExtractedField:
        """Extract date using patterns."""
        patterns = self.DATE_PATTERNS if field_name == "invoice_date" else [
            r"(?:due\s*date|pay\s*by)\s*[:\-]?\s*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4})",
        ]
        matches = self._try_patterns(text, patterns)
        parsed_dates = []
        for m in matches:
            parsed = self._parse_date(m)
            if parsed:
                parsed_dates.append(parsed)

        if parsed_dates:
            return ExtractedField(
                value=parsed_dates[0],
                status=ExtractionStatus.EXTRACTED,
                confidence=0.85,
                source="regex",
                raw_match=matches[0],
                alternatives=parsed_dates[1:],
            )
        return ExtractedField(
            value=None,
            status=ExtractionStatus.NOT_FOUND,
            confidence=0.0,
            source="regex",
            notes=f"No {field_name} pattern matched",
        )

    def extract_party(self, text: str, party_type: str) -> Party:
        """Extract supplier or buyer party details."""
        party = Party()
        party_type_lower = party_type.lower()

        name_patterns = [
            rf"{party_type_lower}\s*[:\-]\s*([A-Za-z0-9\s\.\,\&\-\']+?)(?:\n|Address|GSTIN|PAN|$)",
            rf"(?:from|to)\s*[:\-]\s*([A-Za-z0-9\s\.\,\&\-\']+?)(?:\n|Address|GSTIN|PAN|$)",
        ]
        name_matches = self._try_patterns(text, name_patterns)
        if name_matches:
            party.name = name_matches[0].strip()[:200]
            party.raw_text = name_matches[0]
            party.confidence = 0.8
            party.status = ExtractionStatus.EXTRACTED

        party_section = self._extract_party_section(text, party_type)
        if party_section:
            gstin_matches = self._try_patterns(party_section, [self.GSTIN_PATTERN])
            if gstin_matches:
                party.gstin = gstin_matches[0]
                party.confidence = max(party.confidence, 0.95)

            pan_matches = self._try_patterns(party_section, [self.PAN_PATTERN])
            if pan_matches:
                party.pan = pan_matches[0]

        addr_section = self._extract_address_section(text, party_type)
        if addr_section:
            party.address = addr_section[:500]
            party.confidence = max(party.confidence, 0.7)

        return party

    def _extract_party_section(self, text: str, party_type: str) -> Optional[str]:
        """Extract text section for a specific party."""
        party_lower = party_type.lower()
        patterns = [
            rf"{party_lower}\s*[:\-].*?(?=\n\s*(?:buyer|supplier|invoice|total|$))",
            rf"(?:from|to)\s*[:\-].*?(?=\n\s*(?:buyer|supplier|invoice|total|$))",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                return match.group(0)
        return None

    def _extract_address_section(self, text: str, party_type: str) -> Optional[str]:
        """Extract address block for party."""
        party_lower = party_type.lower()
        patterns = [
            rf"{party_lower}\s*[:\-].*?(?=\n\s*(?:buyer|supplier|invoice|total|gst|pan|$))",
            rf"(?:from|to)\s*[:\-].*?(?=\n\s*(?:buyer|supplier|invoice|total|gst|pan|$))",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                addr = match.group(0)
                addr = re.sub(rf"{party_lower}\s*[:\-]\s*", "", addr, flags=re.IGNORECASE)
                addr = re.sub(r"(?:gst|pan|phone|email|mobile).*$", "", addr, flags=re.IGNORECASE | re.MULTILINE)
                return addr.strip()
        return None

    def extract_amounts(self, text: str) -> Dict[str, ExtractedField]:
        """Extract subtotal, tax, total amounts."""
        amounts = {}

        total_patterns = [
            r"(?:grand\s*total|total\s*amount|amount\s*payable|net\s*payable)\s*[:\-]?\s*₹?\s*([\d,]+\.?\d*)",
            r"total\s*[:\-]?\s*₹?\s*([\d,]+\.?\d*)",
        ]
        subtotal_patterns = [
            r"(?:sub\s*total|subtotal|taxable\s*value|assessable\s*value)\s*[:\-]?\s*₹?\s*([\d,]+\.?\d*)",
        ]
        tax_patterns = [
            r"(?:total\s*tax|tax\s*amount|gst\s*total|igst|cgst|sgst|tax\s*\(\d+%\))\s*[:\-]?\s*₹?\s*([\d,]+\.?\d*)",
        ]

        for field_name, patterns, confidence in [
            ("total_amount", total_patterns, 0.9),
            ("subtotal", subtotal_patterns, 0.85),
            ("tax_total", tax_patterns, 0.85),
        ]:
            matches = self._try_patterns(text, patterns)
            parsed = [self._parse_amount(m) for m in matches]
            parsed = [p for p in parsed if p is not None]
            if parsed:
                amounts[field_name] = ExtractedField(
                    value=parsed[0],
                    status=ExtractionStatus.EXTRACTED,
                    confidence=confidence,
                    source="regex",
                    raw_match=matches[0],
                    alternatives=parsed[1:],
                )
            else:
                amounts[field_name] = ExtractedField(
                    value=None,
                    status=ExtractionStatus.NOT_FOUND,
                    confidence=0.0,
                    source="regex",
                    notes=f"No {field_name} pattern matched",
                )
        return amounts

    def extract_currency(self, text: str) -> ExtractedField:
        """Extract currency from text."""
        currency_patterns = [
            r"(INR|₹|Rs\.?|USD|\$|EUR|€|GBP|£)",
        ]
        matches = self._try_patterns(text, currency_patterns)
        currency_map = {"₹": "INR", "Rs": "INR", "Rs.": "INR", "INR": "INR", "RS": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
        if matches:
            currency = currency_map.get(matches[0].upper(), matches[0].upper())
            return ExtractedField(
                value=currency,
                status=ExtractionStatus.EXTRACTED,
                confidence=0.95,
                source="regex",
                raw_match=matches[0],
            )
        return ExtractedField(
            value="INR",
            status=ExtractionStatus.EXTRACTED,
            confidence=0.5,
            source="default",
            notes="Defaulted to INR",
        )

    def extract_items(self, text: str) -> List[InvoiceItem]:
        """Extract line items from invoice text."""
        items = []

        lines = text.split("\n")
        item_lines = []
        in_item_section = False

        for line in lines:
            line_lower = line.lower().strip()
            if any(kw in line_lower for kw in ["description", "item", "particulars", "details", "hsn", "qty", "rate", "amount"]):
                in_item_section = True
                continue
            if in_item_section and any(kw in line_lower for kw in ["total", "subtotal", "tax", "grand", "amount payable"]):
                break
            if in_item_section and line.strip():
                item_lines.append(line.strip())

        for raw_line in item_lines:
            item = self._parse_item_line(raw_line)
            if item:
                items.append(item)

        if not items:
            items = self._fallback_item_extraction(text)

        return items

    def _parse_item_line(self, line: str) -> Optional[InvoiceItem]:
        """Parse a single item line."""
        tokens = re.split(r"\s{2,}|\t", line.strip())
        tokens = [t for t in tokens if t]

        if len(tokens) < 2:
            return None

        description = tokens[0]
        qty = None
        unit = None
        unit_price = None
        total_price = None

        amounts_found = []
        for token in tokens[1:]:
            amt = self._parse_amount(token)
            if amt is not None:
                amounts_found.append(amt)
            elif qty is None:
                qty_match = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", token)
                if qty_match:
                    qty = float(qty_match.group(1))
                    unit = qty_match.group(2).strip() or None

        if len(amounts_found) >= 2:
            unit_price = amounts_found[0]
            total_price = amounts_found[-1]
        elif len(amounts_found) == 1:
            if qty and qty > 1:
                unit_price = amounts_found[0] / qty if qty else amounts_found[0]
                total_price = amounts_found[0]
            else:
                unit_price = amounts_found[0]

        if not description or len(description) < 2:
            return None

        return InvoiceItem(
            description=description[:200],
            quantity=qty,
            unit=unit,
            unit_price=unit_price,
            total_price=total_price,
            status=ExtractionStatus.EXTRACTED if (qty or unit_price or total_price) else ExtractionStatus.PARTIAL,
            confidence=0.7 if (qty or unit_price or total_price) else 0.4,
            raw_text=line,
        )

    def _fallback_item_extraction(self, text: str) -> List[InvoiceItem]:
        """Fallback: find lines with amounts that look like items."""
        items = []
        lines = text.split("\n")
        for line in lines:
            if re.search(r"[\d,]+\.?\d*", line) and len(line.strip()) > 10:
                if not any(kw in line.lower() for kw in ["total", "subtotal", "tax", "gst", "invoice", "date", "gstin", "pan"]):
                    item = self._parse_item_line(line)
                    if item:
                        items.append(item)
        return items[:20]

    async def _llm_resolve_ambiguous(self, text: str, field_name: str, candidates: List[str]) -> Optional[str]:
        """Use LLM to resolve ambiguous field."""
        if not self.use_llm_for_ambiguous or not candidates:
            return None

        prompt = f"""From the following invoice text, determine the correct {field_name}.
Candidates found: {candidates}

Invoice text:
{text[:3000]}

Return only the correct value, or "UNCERTAIN" if unclear."""
        system = "You are an invoice data extraction expert. Return only the extracted value."

        result = await self._llm_extract(prompt, system)
        result = result.strip()
        if result and result != "UNCERTAIN":
            return result
        return None

    async def extract(self, text: str) -> ExtractedInvoice:
        """
        Extract all invoice fields from OCR text.

        Args:
            text: Clean OCR text from text_extraction.py

        Returns:
            ExtractedInvoice with all fields and metadata.
        """
        logger.info(f"Extracting fields from text ({len(text)} chars)")

        invoice_number = self.extract_invoice_number(text)
        invoice_date = self.extract_date(text, "invoice_date")
        due_date = self.extract_date(text, "due_date")

        supplier = self.extract_party(text, "supplier")
        buyer = self.extract_party(text, "buyer")

        amounts = self.extract_amounts(text)
        subtotal = amounts.get("subtotal", ExtractedField(None, ExtractionStatus.NOT_FOUND, 0.0, "regex"))
        tax_total = amounts.get("tax_total", ExtractedField(None, ExtractionStatus.NOT_FOUND, 0.0, "regex"))
        total_amount = amounts.get("total_amount", ExtractedField(None, ExtractionStatus.NOT_FOUND, 0.0, "regex"))

        currency = self.extract_currency(text)

        payment_terms = ExtractedField(
            value=None,
            status=ExtractionStatus.NOT_FOUND,
            confidence=0.0,
            source="regex",
            notes="Not implemented",
        )

        notes = ExtractedField(
            value=None,
            status=ExtractionStatus.NOT_FOUND,
            confidence=0.0,
            source="regex",
            notes="Not implemented",
        )

        items = self.extract_items(text)

        extraction_metadata = {
            "text_length": len(text),
            "items_found": len(items),
            "fields_extracted": sum(1 for f in [
                invoice_number, invoice_date, due_date,
                subtotal, tax_total, total_amount, currency
            ] if f.status == ExtractionStatus.EXTRACTED),
            "used_llm": False,
        }

        return ExtractedInvoice(
            invoice_number=invoice_number,
            invoice_date=invoice_date,
            due_date=due_date,
            supplier=supplier,
            buyer=buyer,
            items=items,
            subtotal=subtotal,
            tax_total=tax_total,
            total_amount=total_amount,
            currency=currency,
            payment_terms=payment_terms,
            notes=notes,
            raw_text=text,
            extraction_metadata=extraction_metadata,
        )


async def extract_invoice_fields(text: str, **kwargs) -> ExtractedInvoice:
    """
    Convenience function to extract invoice fields from text.

    Args:
        text: Clean OCR text.
        **kwargs: Passed to FieldExtractor constructor.

    Returns:
        ExtractedInvoice with all fields.
    """
    extractor = FieldExtractor(**kwargs)
    return await extractor.extract(text)


def extract_invoice_fields_sync(text: str, **kwargs) -> ExtractedInvoice:
    """
    Synchronous wrapper for extract_invoice_fields.

    Args:
        text: Clean OCR text.
        **kwargs: Passed to FieldExtractor constructor.

    Returns:
        ExtractedInvoice with all fields.
    """
    import asyncio
    return asyncio.run(extract_invoice_fields(text, **kwargs))


# =============================================================================
# FILE: ocr/validation.py
# =============================================================================
"""
Invoice validation.

Validates extracted invoice fields for completeness, consistency, and correctness.
Returns structured result with errors, warnings, and normalized data.
"""

import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """A single validation issue."""
    severity: ValidationSeverity
    code: str
    message: str
    field_path: str
    expected: Any = None
    actual: Any = None
    suggestion: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity.value,
            "code": self.code,
            "message": self.message,
            "field_path": self.field_path,
            "expected": self.expected,
            "actual": self.actual,
            "suggestion": self.suggestion,
        }


@dataclass
class ValidationResult:
    """Complete validation result."""
    valid: bool
    errors: List[ValidationIssue]
    warnings: List[ValidationIssue]
    info: List[ValidationIssue]
    normalized_data: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": [w.to_dict() for w in self.warnings],
            "info": [i.to_dict() for i in self.info],
            "normalized_data": self.normalized_data,
        }

    def add_error(self, code: str, message: str, field_path: str, expected: Any = None, actual: Any = None, suggestion: Optional[str] = None):
        self.errors.append(ValidationIssue(ValidationSeverity.ERROR, code, message, field_path, expected, actual, suggestion))
        self.valid = False

    def add_warning(self, code: str, message: str, field_path: str, expected: Any = None, actual: Any = None, suggestion: Optional[str] = None):
        self.warnings.append(ValidationIssue(ValidationSeverity.WARNING, code, message, field_path, expected, actual, suggestion))

    def add_info(self, code: str, message: str, field_path: str, expected: Any = None, actual: Any = None, suggestion: Optional[str] = None):
        self.info.append(ValidationIssue(ValidationSeverity.INFO, code, message, field_path, expected, actual, suggestion))


class InvoiceValidator:
    """
    Validate extracted invoice data.

    Checks:
    - Required fields present
    - Data type correctness
    - Arithmetic consistency (qty * unit_price = total, subtotal + tax = total)
    - Value ranges and sanity checks
    - GSTIN/PAN format validation
    - Date format validation
    """

    REQUIRED_FIELDS = [
        "invoice_number",
        "invoice_date",
        "supplier.name",
        "buyer.name",
        "total_amount",
    ]

    REQUIRED_ITEM_FIELDS = ["description"]

    MAX_ITEMS = 100
    MAX_DESCRIPTION_LENGTH = 500
    MAX_AMOUNT = 10_000_000_000
    MAX_QUANTITY = 1_000_000
    MAX_UNIT_PRICE = 10_000_000

    GSTIN_REGEX = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
    PAN_REGEX = r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$"

    def __init__(
        self,
        tolerance: float = 0.02,
        require_gstin: bool = True,
        require_items: bool = True,
        strict_dates: bool = True,
    ):
        """
        Initialize validator.

        Args:
            tolerance: Relative tolerance for arithmetic checks (default 2%).
            require_gstin: Whether GSTIN is required for Indian invoices.
            require_items: Whether at least one line item is required.
            strict_dates: Whether to enforce strict date validation.
        """
        self.tolerance = tolerance
        self.require_gstin = require_gstin
        self.require_items = require_items
        self.strict_dates = strict_dates

    def validate(self, invoice: ExtractedInvoice) -> ValidationResult:
        """
        Validate complete extracted invoice.

        Args:
            invoice: ExtractedInvoice from field_extraction.py

        Returns:
            ValidationResult with errors, warnings, and normalized data.
        """
        result = ValidationResult(
            valid=True,
            errors=[],
            warnings=[],
            info=[],
            normalized_data={},
        )

        self._validate_required_fields(invoice, result)
        self._validate_data_types(invoice, result)
        self._validate_supplier_buyer(invoice, result)
        self._validate_items(invoice, result)
        self._validate_amounts(invoice, result)
        self._validate_arithmetic(invoice, result)
        self._validate_dates(invoice, result)
        self._validate_gstin_pan(invoice, result)
        self._build_normalized_data(invoice, result)

        return result

    def _validate_required_fields(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Check required fields are present and extracted."""
        field_map = {
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date,
            "supplier.name": invoice.supplier,
            "buyer.name": invoice.buyer,
            "total_amount": invoice.total_amount,
        }

        for field_name, field_obj in field_map.items():
            if field_name in ("supplier.name", "buyer.name"):
                actual_value = field_obj.name if isinstance(field_obj, Party) else None
                status = field_obj.status if isinstance(field_obj, Party) else ExtractionStatus.NOT_FOUND
            else:
                actual_value = field_obj.value if isinstance(field_obj, ExtractedField) else None
                status = field_obj.status if isinstance(field_obj, ExtractedField) else ExtractionStatus.NOT_FOUND

            if status == ExtractionStatus.NOT_FOUND:
                result.add_error(
                    "REQUIRED_FIELD_MISSING",
                    f"Required field '{field_name}' not found in extraction",
                    field_name,
                    expected="extracted value",
                    actual="not_found",
                    suggestion="Check OCR quality or field extraction patterns",
                )
            elif status == ExtractionStatus.PARTIAL:
                result.add_warning(
                    "REQUIRED_FIELD_PARTIAL",
                    f"Required field '{field_name}' partially extracted",
                    field_name,
                    expected="complete value",
                    actual=str(actual_value)[:100],
                )
            elif status == ExtractionStatus.LOW_CONFIDENCE:
                result.add_warning(
                    "REQUIRED_FIELD_LOW_CONFIDENCE",
                    f"Required field '{field_name}' has low confidence",
                    field_name,
                    expected="high confidence",
                    actual=f"confidence={field_obj.confidence:.2f}",
                )

        if self.require_items and not invoice.items:
            result.add_error(
                "NO_ITEMS",
                "No line items found on invoice",
                "items",
                expected="at least 1 item",
                actual="0 items",
                suggestion="Check item extraction patterns or OCR quality",
            )

    def _validate_data_types(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate data types of extracted fields."""
        if invoice.invoice_number.value is not None:
            if not isinstance(invoice.invoice_number.value, str):
                result.add_error(
                    "INVALID_TYPE",
                    "invoice_number must be string",
                    "invoice_number",
                    expected="string",
                    actual=type(invoice.invoice_number.value).__name__,
                )

        if invoice.total_amount.value is not None:
            if not isinstance(invoice.total_amount.value, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    "total_amount must be numeric",
                    "total_amount",
                    expected="number",
                    actual=type(invoice.total_amount.value).__name__,
                )

        for i, item in enumerate(invoice.items):
            if item.quantity is not None and not isinstance(item.quantity, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    f"Item {i} quantity must be numeric",
                    f"items[{i}].quantity",
                    expected="number",
                    actual=type(item.quantity).__name__,
                )
            if item.unit_price is not None and not isinstance(item.unit_price, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    f"Item {i} unit_price must be numeric",
                    f"items[{i}].unit_price",
                    expected="number",
                    actual=type(item.unit_price).__name__,
                )
            if item.total_price is not None and not isinstance(item.total_price, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    f"Item {i} total_price must be numeric",
                    f"items[{i}].total_price",
                    expected="number",
                    actual=type(item.total_price).__name__,
                )

    def _validate_supplier_buyer(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate supplier and buyer party information."""
        for party_name, party in [("supplier", invoice.supplier), ("buyer", invoice.buyer)]:
            if party.name:
                if len(party.name) > self.MAX_DESCRIPTION_LENGTH:
                    result.add_warning(
                        "NAME_TOO_LONG",
                        f"{party_name} name exceeds maximum length",
                        f"{party_name}.name",
                        expected=f"<={self.MAX_DESCRIPTION_LENGTH} chars",
                        actual=f"{len(party.name)} chars",
                    )

            if party.gstin and not self._validate_gstin(party.gstin):
                result.add_warning(
                    "INVALID_GSTIN_FORMAT",
                    f"{party_name} GSTIN format invalid",
                    f"{party_name}.gstin",
                    expected="valid GSTIN format",
                    actual=party.gstin,
                    suggestion="Verify GSTIN: 2 digits + 5 letters + 4 digits + 1 letter + 1 digit + Z + 1 alphanumeric",
                )

            if party.pan and not self._validate_pan(party.pan):
                result.add_warning(
                    "INVALID_PAN_FORMAT",
                    f"{party_name} PAN format invalid",
                    f"{party_name}.pan",
                    expected="valid PAN format (5 letters + 4 digits + 1 letter)",
                    actual=party.pan,
                )

    def _validate_items(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate line items."""
        if len(invoice.items) > self.MAX_ITEMS:
            result.add_warning(
                "TOO_MANY_ITEMS",
                f"Invoice has {len(invoice.items)} items (max {self.MAX_ITEMS})",
                "items",
                expected=f"<={self.MAX_ITEMS}",
                actual=len(invoice.items),
            )

        for i, item in enumerate(invoice.items):
            path = f"items[{i}]"

            if not item.description or len(item.description.strip()) < 2:
                result.add_error(
                    "MISSING_DESCRIPTION",
                    f"Item {i} missing or too short description",
                    f"{path}.description",
                    expected="non-empty string",
                    actual=item.description or "empty",
                )

            if item.description and len(item.description) > self.MAX_DESCRIPTION_LENGTH:
                result.add_warning(
                    "DESCRIPTION_TOO_LONG",
                    f"Item {i} description exceeds maximum length",
                    f"{path}.description",
                    expected=f"<={self.MAX_DESCRIPTION_LENGTH} chars",
                    actual=f"{len(item.description)} chars",
                )

            if item.quantity is not None:
                if item.quantity <= 0:
                    result.add_error(
                        "INVALID_QUANTITY",
                        f"Item {i} quantity must be positive",
                        f"{path}.quantity",
                        expected="> 0",
                        actual=item.quantity,
                    )
                elif item.quantity > self.MAX_QUANTITY:
                    result.add_warning(
                        "QUANTITY_UNUSUALLY_HIGH",
                        f"Item {i} quantity unusually high",
                        f"{path}.quantity",
                        expected=f"<={self.MAX_QUANTITY}",
                        actual=item.quantity,
                    )

            if item.unit_price is not None:
                if item.unit_price < 0:
                    result.add_error(
                        "NEGATIVE_UNIT_PRICE",
                        f"Item {i} unit_price cannot be negative",
                        f"{path}.unit_price",
                        expected=">= 0",
                        actual=item.unit_price,
                    )
                elif item.unit_price > self.MAX_UNIT_PRICE:
                    result.add_warning(
                        "UNIT_PRICE_UNUSUALLY_HIGH",
                        f"Item {i} unit_price unusually high",
                        f"{path}.unit_price",
                        expected=f"<={self.MAX_UNIT_PRICE}",
                        actual=item.unit_price,
                    )

            if item.total_price is not None:
                if item.total_price < 0:
                    result.add_error(
                        "NEGATIVE_TOTAL_PRICE",
                        f"Item {i} total_price cannot be negative",
                        f"{path}.total_price",
                        expected=">= 0",
                        actual=item.total_price,
                    )

    def _validate_amounts(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate monetary amounts."""
        for field_name, field_obj in [
            ("subtotal", invoice.subtotal),
            ("tax_total", invoice.tax_total),
            ("total_amount", invoice.total_amount),
        ]:
            if field_obj.value is not None:
                if not isinstance(field_obj.value, (int, float)):
                    continue
                if field_obj.value < 0:
                    result.add_error(
                        "NEGATIVE_AMOUNT",
                        f"{field_name} cannot be negative",
                        field_name,
                        expected=">= 0",
                        actual=field_obj.value,
                    )
                elif field_obj.value > self.MAX_AMOUNT:
                    result.add_warning(
                        "AMOUNT_UNUSUALLY_HIGH",
                        f"{field_name} unusually high",
                        field_name,
                        expected=f"<={self.MAX_AMOUNT}",
                        actual=field_obj.value,
                    )

    def _validate_arithmetic(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate arithmetic consistency."""
        if invoice.subtotal.value is not None and invoice.tax_total.value is not None and invoice.total_amount.value is not None:
            expected_total = invoice.subtotal.value + invoice.tax_total.value
            actual_total = invoice.total_amount.value
            if not self._approx_equal(expected_total, actual_total):
                diff = abs(expected_total - actual_total)
                result.add_error(
                    "ARITHMETIC_MISMATCH",
                    f"subtotal + tax_total ({expected_total:.2f}) != total_amount ({actual_total:.2f})",
                    "total_amount",
                    expected=round(expected_total, 2),
                    actual=actual_total,
                    suggestion=f"Difference: {diff:.2f}. Check tax calculation or missing charges.",
                )

        if invoice.items:
            items_subtotal = sum(item.total_price for item in invoice.items if item.total_price is not None)
            if items_subtotal > 0 and invoice.subtotal.value is not None:
                if not self._approx_equal(items_subtotal, invoice.subtotal.value):
                    result.add_warning(
                        "ITEMS_SUBTOTAL_MISMATCH",
                        f"Sum of item totals ({items_subtotal:.2f}) != invoice subtotal ({invoice.subtotal.value:.2f})",
                        "subtotal",
                        expected=round(items_subtotal, 2),
                        actual=invoice.subtotal.value,
                    )

            for i, item in enumerate(invoice.items):
                if item.quantity is not None and item.unit_price is not None and item.total_price is not None:
                    expected = item.quantity * item.unit_price
                    if not self._approx_equal(expected, item.total_price):
                        result.add_warning(
                            "ITEM_ARITHMETIC_MISMATCH",
                            f"Item {i} qty * unit_price ({expected:.2f}) != total_price ({item.total_price:.2f})",
                            f"items[{i}].total_price",
                            expected=round(expected, 2),
                            actual=item.total_price,
                        )

    def _validate_dates(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate date fields."""
        from datetime import datetime, date

        for field_name, field_obj in [
            ("invoice_date", invoice.invoice_date),
            ("due_date", invoice.due_date),
        ]:
            if field_obj.value:
                try:
                    parsed = datetime.strptime(field_obj.value, "%Y-%m-%d").date()
                    if self.strict_dates:
                        if parsed > date.today():
                            result.add_warning(
                                "FUTURE_DATE",
                                f"{field_name} is in the future",
                                field_name,
                                expected="<= today",
                                actual=field_obj.value,
                            )
                        if parsed < date(2000, 1, 1):
                            result.add_warning(
                                "DATE_TOO_OLD",
                                f"{field_name} is very old",
                                field_name,
                                expected=">= 2000-01-01",
                                actual=field_obj.value,
                            )
                except ValueError:
                    result.add_error(
                        "INVALID_DATE_FORMAT",
                        f"{field_name} has invalid format (expected YYYY-MM-DD)",
                        field_name,
                        expected="YYYY-MM-DD",
                        actual=field_obj.value,
                    )

        if invoice.invoice_date.value and invoice.due_date.value:
            try:
                inv_date = datetime.strptime(invoice.invoice_date.value, "%Y-%m-%d").date()
                due_date = datetime.strptime(invoice.due_date.value, "%Y-%m-%d").date()
                if due_date < inv_date:
                    result.add_warning(
                        "DUE_BEFORE_INVOICE",
                        "due_date is before invoice_date",
                        "due_date",
                        expected=">= invoice_date",
                        actual=invoice.due_date.value,
                    )
            except ValueError:
                pass

    def _validate_gstin_pan(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate GSTIN and PAN formats."""
        if self.require_gstin:
            if not invoice.supplier.gstin:
                result.add_warning(
                    "MISSING_SUPPLIER_GSTIN",
                    "Supplier GSTIN not found (required for Indian invoices)",
                    "supplier.gstin",
                    expected="valid GSTIN",
                    actual="not_found",
                )
            if not invoice.buyer.gstin:
                result.add_warning(
                    "MISSING_BUYER_GSTIN",
                    "Buyer GSTIN not found (required for Indian invoices)",
                    "buyer.gstin",
                    expected="valid GSTIN",
                    actual="not_found",
                )

    def _build_normalized_data(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Build normalized output data preserving original values."""
        result.normalized_data = {
            "invoice_number": invoice.invoice_number.value,
            "invoice_date": invoice.invoice_date.value,
            "due_date": invoice.due_date.value,
            "supplier": {
                "name": invoice.supplier.name,
                "address": invoice.supplier.address,
                "gstin": invoice.supplier.gstin,
                "pan": invoice.supplier.pan,
            },
            "buyer": {
                "name": invoice.buyer.name,
                "address": invoice.buyer.address,
                "gstin": invoice.buyer.gstin,
                "pan": invoice.buyer.pan,
            },
            "items": [
                {
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit": item.unit,
                    "unit_price": item.unit_price,
                    "total_price": item.total_price,
                    "tax_rate": item.tax_rate,
                    "tax_amount": item.tax_amount,
                    "hsnsac": item.hsnsac,
                }
                for item in invoice.items
            ],
            "subtotal": invoice.subtotal.value,
            "tax_total": invoice.tax_total.value,
            "total_amount": invoice.total_amount.value,
            "currency": invoice.currency.value,
            "payment_terms": invoice.payment_terms.value,
            "notes": invoice.notes.value,
        }

    def _validate_gstin(self, gstin: str) -> bool:
        """Validate GSTIN format."""
        import re
        return bool(re.match(self.GSTIN_REGEX, gstin))

    def _validate_pan(self, pan: str) -> bool:
        """Validate PAN format."""
        import re
        return bool(re.match(self.PAN_REGEX, pan))

    def _approx_equal(self, a: float, b: float) -> bool:
        """Check if two floats are approximately equal within tolerance."""
        if a == b:
            return True
        if a == 0:
            return abs(b) < 0.01
        return abs(a - b) / abs(a) <= self.tolerance


def validate_invoice(invoice: ExtractedInvoice, **kwargs) -> ValidationResult:
    """
    Convenience function to validate an extracted invoice.

    Args:
        invoice: ExtractedInvoice from field_extraction.py
        **kwargs: Passed to InvoiceValidator constructor.

    Returns:
        ValidationResult with validation outcome.
    """
    validator = InvoiceValidator(**kwargs)
    return validator.validate(invoice)


def validate_invoice_dict(data: Dict[str, Any], **kwargs) -> ValidationResult:
    """
    Validate invoice from dictionary (e.g., JSON input).

    Args:
        data: Dictionary with invoice fields.
        **kwargs: Passed to InvoiceValidator constructor.

    Returns:
ValidationResult with validation outcome.
    """

    def to_field(d: Dict, key: str, default=None) -> ExtractedField:
        v = d.get(key, default)
        if isinstance(v, dict):
            return ExtractedField(
                value=v.get("value"),
                status=ExtractionStatus(v.get("status", "not_found")),
                confidence=v.get("confidence", 0.0),
                source=v.get("source", "dict"),
            )
        return ExtractedField(value=v, status=ExtractionStatus.EXTRACTED if v is not None else ExtractionStatus.NOT_FOUND, confidence=1.0, source="dict")

    def to_party(d: Dict) -> Party:
        return Party(
            name=d.get("name"),
            address=d.get("address"),
            gstin=d.get("gstin"),
            pan=d.get("pan"),
            status=ExtractionStatus.EXTRACTED if d.get("name") else ExtractionStatus.NOT_FOUND,
        )

    def to_item(d: Dict) -> InvoiceItem:
        return InvoiceItem(
            description=d.get("description", ""),
            quantity=d.get("quantity"),
            unit=d.get("unit"),
            unit_price=d.get("unit_price"),
            total_price=d.get("total_price"),
            tax_rate=d.get("tax_rate"),
            tax_amount=d.get("tax_amount"),
            hsnsac=d.get("hsnsac"),
        )

    invoice = ExtractedInvoice(
        invoice_number=to_field(data, "invoice_number"),
        invoice_date=to_field(data, "invoice_date"),
        due_date=to_field(data, "due_date"),
        supplier=to_party(data.get("supplier", {})),
        buyer=to_party(data.get("buyer", {})),
        items=[to_item(i) for i in data.get("items", [])],
        subtotal=to_field(data, "subtotal"),
        tax_total=to_field(data, "tax_total"),
        total_amount=to_field(data, "total_amount"),
        currency=to_field(data, "currency", "INR"),
        payment_terms=to_field(data, "payment_terms"),
        notes=to_field(data, "notes"),
        raw_text=data.get("raw_text", ""),
        extraction_metadata=data.get("extraction_metadata", {}),
    )

    return validate_invoice(invoice, **kwargs)


# =============================================================================
# FILE: rag/ingestion.py
# =============================================================================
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


# =============================================================================
# FILE: rag/chunking.py
# =============================================================================
"""
RAG document chunking strategies.

Pure chunking logic - no retrieval, no database, no external APIs.
Deterministic, testable, preserves semantic meaning.
"""

import hashlib
import logging
from typing import List, Dict, Any, Optional, Iterator
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class ChunkingError(Exception):
    """Base exception for chunking errors."""
    pass


@dataclass
class Chunk:
    """A single document chunk with metadata."""
    chunk_id: str
    text: str
    source: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "source": self.source,
            "metadata": self.metadata,
        }

    def __len__(self) -> int:
        return len(self.text)


class ChunkingStrategy(ABC):
    """Abstract base for chunking strategies."""

    @abstractmethod
    def chunk(self, text: str, source: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Split text into chunks."""
        pass

    def _generate_chunk_id(self, source: str, index: int, text: str) -> str:
        """Generate deterministic chunk ID."""
        content_hash = hashlib.sha256(f"{source}:{index}:{text[:100]}".encode()).hexdigest()[:12]
        return f"{source}_{index}_{content_hash}"


class FixedSizeChunker(ChunkingStrategy):
    """Fixed-size chunking with configurable overlap."""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separator: str = "\n\n",
        min_chunk_size: int = 100,
    ):
        """
        Initialize fixed-size chunker.

        Args:
            chunk_size: Target chunk size in characters.
            chunk_overlap: Overlap between consecutive chunks.
            separator: Preferred split separator (paragraph boundary).
            min_chunk_size: Minimum chunk size to keep.
        """
        if chunk_overlap >= chunk_size:
            raise ChunkingError("chunk_overlap must be less than chunk_size")
        if chunk_size <= 0:
            raise ChunkingError("chunk_size must be positive")
        if min_chunk_size < 10:
            raise ChunkingError("min_chunk_size must be at least 10")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separator = separator
        self.min_chunk_size = min_chunk_size

    def chunk(self, text: str, source: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Split text into fixed-size overlapping chunks."""
        if not text or not text.strip():
            return []

        chunks = []
        start = 0
        index = 0

        while start < len(text):
            end = start + self.chunk_size

            if end < len(text):
                sep_pos = text.rfind(self.separator, start, end)
                if sep_pos != -1 and sep_pos > start:
                    end = sep_pos + len(self.separator)

            chunk_text = text[start:end].strip()

            if len(chunk_text) >= self.min_chunk_size:
                chunk_id = self._generate_chunk_id(source, index, chunk_text)
                chunks.append(Chunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    source=source,
                    metadata={
                        **metadata,
                        "chunk_index": index,
                        "start_char": start,
                        "end_char": end,
                        "chunking_strategy": "fixed_size",
                        "chunk_size": self.chunk_size,
                        "chunk_overlap": self.chunk_overlap,
                    },
                ))
                index += 1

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
        separators: Optional[List[str]] = None,
    ):
        """
        Initialize semantic chunker.

        Args:
            max_chunk_size: Maximum chunk size in characters.
            min_chunk_size: Minimum chunk size to keep.
            separators: List of separators to try (default: ["\n\n", "\n", ". ", " "]).
        """
        if max_chunk_size <= min_chunk_size:
            raise ChunkingError("max_chunk_size must be greater than min_chunk_size")

        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size
        self.separators = separators or ["\n\n", "\n", ". ", " "]

    def chunk(self, text: str, source: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Split text into semantic chunks using paragraph boundaries."""
        if not text or not text.strip():
            return []

        paragraphs = self._split_into_paragraphs(text)
        chunks = []
        current_chunk = ""
        current_paragraphs = []
        start_char = 0
        index = 0

        for para in paragraphs:
            para_len = len(para)
            current_len = len(current_chunk)

            if current_len + para_len + 2 <= self.max_chunk_size:
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para
                current_paragraphs.append(para)
            else:
                if current_chunk and len(current_chunk) >= self.min_chunk_size:
                    chunk_id = self._generate_chunk_id(source, index, current_chunk)
                    chunks.append(Chunk(
                        chunk_id=chunk_id,
                        text=current_chunk,
                        source=source,
                        metadata={
                            **metadata,
                            "chunk_index": index,
                            "start_char": start_char,
                            "end_char": start_char + len(current_chunk),
                            "chunking_strategy": "semantic",
                            "paragraph_count": len(current_paragraphs),
                        },
                    ))
                    index += 1
                    start_char += len(current_chunk) + 2

                current_chunk = para
                current_paragraphs = [para]

        if current_chunk and len(current_chunk) >= self.min_chunk_size:
            chunk_id = self._generate_chunk_id(source, index, current_chunk)
            chunks.append(Chunk(
                chunk_id=chunk_id,
                text=current_chunk,
                source=source,
                metadata={
                    **metadata,
                    "chunk_index": index,
                    "start_char": start_char,
                    "end_char": start_char + len(current_chunk),
                    "chunking_strategy": "semantic",
                    "paragraph_count": len(current_paragraphs),
                },
            ))

        return chunks

    def _split_into_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs using configured separators."""
        paragraphs = [text]
        for sep in self.separators:
            new_paragraphs = []
            for para in paragraphs:
                if sep in para:
                    parts = para.split(sep)
                    for i, part in enumerate(parts):
                        if part.strip():
                            if i < len(parts) - 1:
                                new_paragraphs.append(part.strip() + sep)
                            else:
                                new_paragraphs.append(part.strip())
                else:
                    new_paragraphs.append(para)
            paragraphs = new_paragraphs

        return [p.strip() for p in paragraphs if p.strip()]


class SlidingWindowChunker(ChunkingStrategy):
    """Sliding window chunking with fixed step size."""

    def __init__(
        self,
        window_size: int = 1000,
        step_size: int = 500,
        min_chunk_size: int = 100,
    ):
        """
        Initialize sliding window chunker.

        Args:
            window_size: Size of each window in characters.
            step_size: Step between windows (must be <= window_size).
            min_chunk_size: Minimum chunk size to keep.
        """
        if step_size > window_size:
            raise ChunkingError("step_size must be <= window_size")
        if window_size <= 0:
            raise ChunkingError("window_size must be positive")

        self.window_size = window_size
        self.step_size = step_size
        self.min_chunk_size = min_chunk_size

    def chunk(self, text: str, source: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Split text using sliding window."""
        if not text or not text.strip():
            return []

        chunks = []
        start = 0
        index = 0

        while start < len(text):
            end = min(start + self.window_size, len(text))
            chunk_text = text[start:end].strip()

            if len(chunk_text) >= self.min_chunk_size:
                chunk_id = self._generate_chunk_id(source, index, chunk_text)
                chunks.append(Chunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    source=source,
                    metadata={
                        **metadata,
                        "chunk_index": index,
                        "start_char": start,
                        "end_char": end,
                        "chunking_strategy": "sliding_window",
                        "window_size": self.window_size,
                        "step_size": self.step_size,
                    },
                ))
                index += 1

            start += self.step_size

        return chunks


class RecursiveChunker(ChunkingStrategy):
    """Recursive chunking using multiple separators."""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separators: Optional[List[str]] = None,
        min_chunk_size: int = 100,
    ):
        """
        Initialize recursive chunker.

        Args:
            chunk_size: Target chunk size.
            chunk_overlap: Overlap between chunks.
            separators: List of separators in priority order.
            min_chunk_size: Minimum chunk size to keep.
        """
        if chunk_overlap >= chunk_size:
            raise ChunkingError("chunk_overlap must be less than chunk_size")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", ". ", " ", ""]
        self.min_chunk_size = min_chunk_size

    def chunk(self, text: str, source: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Recursively split text using separators."""
        if not text or not text.strip():
            return []

        chunks = self._split_recursive(text, self.separators)
        final_chunks = []
        index = 0

        for chunk_text, start_char, end_char in chunks:
            if len(chunk_text) >= self.min_chunk_size:
                chunk_id = self._generate_chunk_id(source, index, chunk_text)
                final_chunks.append(Chunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    source=source,
                    metadata={
                        **metadata,
                        "chunk_index": index,
                        "start_char": start_char,
                        "end_char": end_char,
                        "chunking_strategy": "recursive",
                    },
                ))
                index += 1

        return final_chunks

    def _split_recursive(
        self,
        text: str,
        separators: List[str]
    ) -> List[tuple[str, int, int]]:
        """Recursively split text and return (chunk_text, start_char, end_char)."""
        if len(text) <= self.chunk_size:
            return [(text.strip(), 0, len(text))] if text.strip() else []

        for sep in separators:
            if sep == "":
                return self._split_by_char(text)
            if sep in text:
                return self._split_by_separator(text, sep)

        return self._split_by_char(text)

    def _split_by_separator(self, text: str, separator: str) -> List[tuple[str, int, int]]:
        """Split by separator and handle oversized parts."""
        parts = text.split(separator)
        chunks = []
        current_pos = 0

        for part in parts:
            part_with_sep = part + (separator if part != parts[-1] else "")
            part_len = len(part_with_sep)

            if part_len > self.chunk_size:
                if chunks and len(chunks[-1][0]) + part_len <= self.chunk_size:
                    last_text, last_start, _ = chunks[-1]
                    chunks[-1] = (last_text + part_with_sep, last_start, current_pos + part_len)
                else:
                    sub_chunks = self._split_recursive(part_with_sep, self.separators[1:])
                    for sub_text, sub_start, sub_end in sub_chunks:
                        chunks.append((sub_text, current_pos + sub_start, current_pos + sub_end))
            else:
                if chunks and len(chunks[-1][0]) + part_len <= self.chunk_size:
                    last_text, last_start, _ = chunks[-1]
                    chunks[-1] = (last_text + part_with_sep, last_start, current_pos + part_len)
                else:
                    chunks.append((part_with_sep.strip(), current_pos, current_pos + part_len))

            current_pos += part_len

        return self._apply_overlap(chunks)

    def _split_by_char(self, text: str) -> List[tuple[str, int, int]]:
        """Split by character when no separator works."""
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append((chunk_text, start, end))
            start = end - self.chunk_overlap
            if start >= len(text):
                break
        return self._apply_overlap(chunks)

    def _apply_overlap(self, chunks: List[tuple[str, int, int]]) -> List[tuple[str, int, int]]:
        """Apply overlap between chunks."""
        if self.chunk_overlap <= 0 or len(chunks) <= 1:
            return chunks

        result = []
        for i, (text, start, end) in enumerate(chunks):
            if i == 0:
                result.append((text, start, end))
            else:
                prev_text = result[-1][0]
                overlap_text = prev_text[-self.chunk_overlap:] if len(prev_text) > self.chunk_overlap else prev_text
                overlapped_text = (overlap_text + " " + text).strip()
                result.append((overlapped_text, start, end))

        return result


def create_chunker(
    strategy: str = "fixed",
    **kwargs
) -> ChunkingStrategy:
    """
    Factory function to create chunking strategy.

    Args:
        strategy: One of "fixed", "semantic", "sliding_window", "recursive".
        **kwargs: Strategy-specific parameters.

    Returns:
        Configured ChunkingStrategy instance.

    Raises:
        ChunkingError: If strategy is unknown.
    """
    strategies = {
        "fixed": FixedSizeChunker,
        "semantic": SemanticChunker,
        "sliding_window": SlidingWindowChunker,
        "recursive": RecursiveChunker,
    }

    if strategy not in strategies:
        raise ChunkingError(f"Unknown chunking strategy: {strategy}. Available: {list(strategies.keys())}")

    return strategies[strategy](**kwargs)


def chunk_text(
    text: str,
    source: str,
    strategy: str = "fixed",
    metadata: Optional[Dict[str, Any]] = None,
    **kwargs
) -> List[Chunk]:
    """
    Convenience function to chunk text.

    Args:
        text: Text to chunk.
        source: Source identifier (filename, URL, doc_id).
        strategy: Chunking strategy name.
        metadata: Additional metadata for chunks.
        **kwargs: Strategy-specific parameters.

    Returns:
        List of Chunk objects.
    """
    chunker = create_chunker(strategy, **kwargs)
    return chunker.chunk(text, source, metadata or {})


def chunk_documents(
    documents: List[Dict[str, Any]],
    strategy: str = "fixed",
    **kwargs
) -> List[Chunk]:
    """
    Chunk multiple documents.

    Args:
        documents: List of dicts with keys: text, source, metadata (optional).
        strategy: Chunking strategy name.
        **kwargs: Strategy-specific parameters.

    Returns:
        List of Chunk objects from all documents.
    """
    chunker = create_chunker(strategy, **kwargs)
    all_chunks = []

    for doc in documents:
        text = doc.get("text", "")
        source = doc.get("source", "unknown")
        metadata = doc.get("metadata", {})
        chunks = chunker.chunk(text, source, metadata)
        all_chunks.extend(chunks)

    return all_chunks