"""
OCR Tool for Mahila Udyam AI Engine.

Orchestrates the OCR pipeline using Sarvam Document AI/OCR.

Flow:
    Invoice Image/PDF
         ↓
    OCR Tool (this file)
         ↓
    OCR Pipeline (ocr/ modules)
         ↓
    Structured Invoice Data

OCR Provider: Sarvam Document AI/OCR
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


# Sarvam OCR Configuration
SARVAM_OCR_API_KEY = _get_env("SARVAM_OCR_API_KEY")
SARVAM_OCR_BASE_URL = _get_env("SARVAM_OCR_BASE_URL", "https://api.sarvam.ai/v1").rstrip("/")
SARVAM_OCR_TIMEOUT = float(_get_env("SARVAM_OCR_TIMEOUT", "60"))
SARVAM_OCR_MAX_RETRIES = int(_get_env("SARVAM_OCR_MAX_RETRIES", "3"))


@dataclass
class OCRResult:
    """Structured result from OCR processing."""
    extracted_text: str = ""
    invoice_fields: dict = field(default_factory=dict)
    validation_status: str = "pending"  # pending, valid, invalid, partial
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    confidence: float = 0.0
    raw_response: dict = field(default_factory=dict)


@dataclass
class InvoiceFields:
    """Expected invoice fields extracted by OCR."""
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    seller_name: Optional[str] = None
    seller_gstin: Optional[str] = None
    seller_address: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    buyer_address: Optional[str] = None
    line_items: list[dict] = field(default_factory=list)
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    currency: str = "INR"
    payment_terms: Optional[str] = None


class OCRToolError(Exception):
    """Base exception for OCR tool errors."""
    pass


class OCRAuthenticationError(OCRToolError):
    """Raised when API authentication fails."""
    pass


class OCRTimeoutError(OCRToolError):
    """Raised when request times out."""
    pass


class OCRAPIError(OCRToolError):
    """Raised when API returns an error response."""
    def __init__(self, message: str, status_code: int, response_body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class OCRClient:
    """
    Client for Sarvam Document AI/OCR.

    Usage:
        client = OCRClient()
        result = await client.process_invoice("path/to/invoice.pdf")
        print(result.extracted_text)
        print(result.invoice_fields)
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = SARVAM_OCR_TIMEOUT,
        max_retries: int = SARVAM_OCR_MAX_RETRIES,
    ):
        """
        Initialize OCR client.

        Args:
            api_key: Sarvam OCR API key. If not provided, reads from SARVAM_OCR_API_KEY env var.
            base_url: API base URL. If not provided, reads from SARVAM_OCR_BASE_URL env var
                      or defaults to https://api.sarvam.ai/v1.
            timeout: Request timeout in seconds.
            max_retries: Maximum number of retry attempts for transient errors.

        Raises:
            ValueError: If API key is not provided and not found in environment.
        """
        self.api_key = api_key or SARVAM_OCR_API_KEY
        if not self.api_key:
            raise ValueError(
                "Sarvam OCR API key is required. Set SARVAM_OCR_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.base_url = (base_url or SARVAM_OCR_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries

        import httpx
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
            },
            timeout=httpx.Timeout(timeout),
        )

        logger.info(f"OCRClient initialized: base_url={self.base_url}")

    async def close(self):
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "OCRClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        files: Optional[dict] = None,
        data: Optional[dict] = None,
        json_data: Optional[dict] = None,
    ) -> dict:
        """
        Make HTTP request with retry logic.

        Args:
            method: HTTP method (POST for file upload)
            endpoint: API endpoint path.
            files: File upload data.
            data: Form data.
            json_data: JSON request body.

        Returns:
            Parsed JSON response.

        Raises:
            OCRAuthenticationError: On 401.
            OCRTimeoutError: On timeout.
            OCRAPIError: On other HTTP errors.
        """
        import httpx
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await self._client.request(
                    method=method,
                    url=endpoint,
                    files=files,
                    data=data,
                    json=json_data,
                )

                if response.status_code == 401:
                    raise OCRAuthenticationError("Invalid API key")
                elif response.status_code >= 500:
                    raise OCRAPIError(
                        f"Server error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )
                elif response.status_code >= 400:
                    raise OCRAPIError(
                        f"Client error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )

                return response.json()

            except httpx.TimeoutException as e:
                last_exception = OCRTimeoutError(f"Request timed out after {self.timeout}s")
                logger.warning(f"Attempt {attempt + 1} timed out: {e}")
            except httpx.RequestError as e:
                last_exception = OCRToolError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
            except (OCRAuthenticationError, OCRAPIError):
                raise

            if attempt < self.max_retries:
                import asyncio
                await asyncio.sleep(2 ** attempt)

        raise last_exception or OCRToolError("Max retries exceeded")

    async def process_invoice(
        self,
        file_path: str,
        document_type: str = "invoice",
        language: str = "en",
    ) -> OCRResult:
        """
        Process an invoice image/PDF through Sarvam Document AI.

        Args:
            file_path: Path to invoice image or PDF file
            document_type: Type of document (invoice, receipt, etc.)
            language: Expected language code

        Returns:
            OCRResult with extracted text, invoice fields, validation status, warnings, errors

        Raises:
            OCRToolError: On any API or network error
        """
        # Validate file exists
        path = Path(file_path)
        if not path.exists():
            raise OCRToolError(f"File not found: {file_path}")

        # Read file (try aiofiles first, fallback to sync)
        try:
            import aiofiles
            async with aiofiles.open(path, "rb") as f:
                file_content = await f.read()
        except ImportError:
            file_content = path.read_bytes()

        # Prepare multipart upload
        files = {
            "file": (path.name, file_content, self._get_mime_type(path.suffix)),
        }
        data = {
            "document_type": document_type,
            "language": language,
        }

        logger.debug(f"Processing invoice: {file_path}")
        response = await self._make_request("POST", "/ocr/document", files=files, data=data)

        # Parse Sarvam OCR response into structured result
        return self._parse_response(response)

    async def process_invoice_bytes(
        self,
        file_bytes: bytes,
        filename: str,
        document_type: str = "invoice",
        language: str = "en",
    ) -> OCRResult:
        """
        Process an invoice from bytes.

        Args:
            file_bytes: File content as bytes
            filename: Original filename (for MIME type detection)
            document_type: Type of document
            language: Expected language code

        Returns:
            OCRResult with extracted text, invoice fields, validation status, warnings, errors
        """
        files = {
            "file": (filename, file_bytes, self._get_mime_type(Path(filename).suffix)),
        }
        data = {
            "document_type": document_type,
            "language": language,
        }

        logger.debug(f"Processing invoice from bytes: {filename}")
        response = await self._make_request("POST", "/ocr/document", files=files, data=data)
        return self._parse_response(response)

    def _get_mime_type(self, suffix: str) -> str:
        """Get MIME type from file extension."""
        mime_types = {
            ".pdf": "application/pdf",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".tiff": "image/tiff",
            ".tif": "image/tiff",
            ".bmp": "image/bmp",
        }
        return mime_types.get(suffix.lower(), "application/octet-stream")

    def _parse_response(self, response: dict) -> OCRResult:
        """
        Parse Sarvam Document AI response into structured OCRResult.

        Expected Sarvam response format (to be confirmed with actual API):
        {
            "text": "extracted text...",
            "fields": {
                "invoice_number": "INV-001",
                "invoice_date": "2024-01-15",
                ...
            },
            "confidence": 0.95,
            "validation": {"status": "valid", "warnings": [], "errors": []}
        }
        """
        result = OCRResult()
        result.raw_response = response

        # Extract text
        result.extracted_text = response.get("text", "") or response.get("extracted_text", "")

        # Extract invoice fields
        fields = response.get("fields", {}) or response.get("invoice_fields", {})
        if fields:
            result.invoice_fields = fields

        # Extract confidence
        result.confidence = float(response.get("confidence", 0.0) or response.get("overall_confidence", 0.0))

        # Extract validation status
        validation = response.get("validation", {})
        if isinstance(validation, dict):
            result.validation_status = validation.get("status", "pending")
            result.warnings = validation.get("warnings", []) or []
            result.errors = validation.get("errors", []) or []
        else:
            result.validation_status = "pending"

        # Normalize invoice fields using InvoiceFields dataclass structure
        normalized = InvoiceFields()
        for key in normalized.__dataclass_fields__:
            if key in result.invoice_fields:
                setattr(normalized, key, result.invoice_fields[key])

        # Add any additional fields from response
        for key, value in result.invoice_fields.items():
            if key not in normalized.__dataclass_fields__:
                setattr(normalized, key, value)

        result.invoice_fields = {k: v for k, v in normalized.__dict__.items() if v is not None}

        return result


# Convenience functions for direct use
async def process_invoice(file_path: str, document_type: str = "invoice", language: str = "en") -> OCRResult:
    """Process an invoice image/PDF through Sarvam Document AI."""
    async with OCRClient() as client:
        return await client.process_invoice(file_path, document_type, language)


async def process_invoice_bytes(file_bytes: bytes, filename: str, document_type: str = "invoice", language: str = "en") -> OCRResult:
    """Process an invoice from bytes through Sarvam Document AI."""
    async with OCRClient() as client:
        return await client.process_invoice_bytes(file_bytes, filename, document_type, language)