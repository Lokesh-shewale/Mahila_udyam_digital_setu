"""
Invoices Tool for Mahila Udyam AI Engine.

Fetches invoice data from backend APIs.

Backend Endpoints:
- GET /api/v1/invoices
- GET /api/v1/invoices/{invoice_id}
- POST /api/v1/invoices (mutation - requires explicit authorization)

AI MUST NOT access PostgreSQL directly. All operations via backend API.
OCR is handled separately in ocr/.
"""

import os
import logging
from typing import Optional
from pathlib import Path

import httpx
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


# Backend API Configuration
BACKEND_BASE_URL = _get_env("BACKEND_BASE_URL", "http://localhost:8000").rstrip("/")
BACKEND_API_KEY = _get_env("BACKEND_API_KEY")
BACKEND_TIMEOUT = float(_get_env("BACKEND_TIMEOUT", "30"))
BACKEND_MAX_RETRIES = int(_get_env("BACKEND_MAX_RETRIES", "3"))


class InvoicesToolError(Exception):
    """Base exception for invoices tool errors."""
    pass


class InvoicesAuthenticationError(InvoicesToolError):
    """Raised when API authentication fails."""
    pass


class InvoicesTimeoutError(InvoicesToolError):
    """Raised when request times out."""
    pass


class InvoicesAPIError(InvoicesToolError):
    """Raised when API returns an error response."""
    def __init__(self, message: str, status_code: int, response_body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class InvoicesClient:
    """
    Client for Mahila Udyam Backend Invoices API.

    Usage:
        client = InvoicesClient()
        invoices = await client.list_invoices("biz_123")
        invoice = await client.get_invoice("biz_123", "inv_456")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = BACKEND_TIMEOUT,
        max_retries: int = BACKEND_MAX_RETRIES,
    ):
        """
        Initialize Invoices client.

        Args:
            api_key: Backend API key. If not provided, reads from BACKEND_API_KEY env var.
            base_url: API base URL. If not provided, reads from BACKEND_BASE_URL env var
                      or defaults to http://localhost:8000.
            timeout: Request timeout in seconds.
            max_retries: Maximum number of retry attempts for transient errors.

        Raises:
            ValueError: If API key is not provided and not found in environment.
        """
        self.api_key = api_key or BACKEND_API_KEY
        if not self.api_key:
            raise ValueError(
                "Backend API key is required. Set BACKEND_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.base_url = (base_url or BACKEND_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(timeout),
        )

        logger.info(f"InvoicesClient initialized: base_url={self.base_url}")

    async def close(self):
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "InvoicesClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict] = None,
        json_data: Optional[dict] = None,
    ) -> dict:
        """
        Make HTTP request with retry logic.

        Args:
            method: HTTP method (GET, POST)
            endpoint: API endpoint path.
            params: Query parameters.
            json_data: JSON request body.

        Returns:
            Parsed JSON response.

        Raises:
            InvoicesAuthenticationError: On 401.
            InvoicesTimeoutError: On timeout.
            InvoicesAPIError: On other HTTP errors.
        """
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await self._client.request(
                    method=method,
                    url=endpoint,
                    params=params,
                    json=json_data,
                )

                if response.status_code == 401:
                    raise InvoicesAuthenticationError("Invalid API key")
                elif response.status_code >= 500:
                    raise InvoicesAPIError(
                        f"Server error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )
                elif response.status_code >= 400:
                    raise InvoicesAPIError(
                        f"Client error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )

                return response.json()

            except httpx.TimeoutException as e:
                last_exception = InvoicesTimeoutError(f"Request timed out after {self.timeout}s")
                logger.warning(f"Attempt {attempt + 1} timed out: {e}")
            except httpx.RequestError as e:
                last_exception = InvoicesToolError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
            except (InvoicesAuthenticationError, InvoicesAPIError):
                raise

            if attempt < self.max_retries:
                import asyncio
                await asyncio.sleep(2 ** attempt)

        raise last_exception or InvoicesToolError("Max retries exceeded")

    # Read operations (safe for AI reasoning)

    async def list_invoices(
        self,
        business_id: str,
        limit: int = 50,
        offset: int = 0,
        status: Optional[str] = None,
        customer_id: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list:
        """
        List invoices for a business.

        Args:
            business_id: Business identifier
            limit: Maximum number of invoices to return
            offset: Pagination offset
            status: Optional status filter (e.g., "paid", "pending", "cancelled")
            customer_id: Optional customer filter
            date_from: Optional start date (ISO format)
            date_to: Optional end date (ISO format)

        Returns:
            List of invoices

        Raises:
            InvoicesToolError: On any API or network error
        """
        endpoint = "/api/v1/invoices"
        params = {
            "business_id": business_id,
            "limit": limit,
            "offset": offset,
        }
        if status is not None:
            params["status"] = status
        if customer_id is not None:
            params["customer_id"] = customer_id
        if date_from is not None:
            params["date_from"] = date_from
        if date_to is not None:
            params["date_to"] = date_to

        logger.debug(f"Listing invoices for business_id={business_id}")
        response = await self._make_request("GET", endpoint, params=params)
        # Normalize to list
        if isinstance(response, dict) and "invoices" in response:
            return response["invoices"]
        if isinstance(response, list):
            return response
        return []

    async def get_invoice(self, business_id: str, invoice_id: str) -> dict:
        """
        Get invoice details by ID.

        Args:
            business_id: Business identifier
            invoice_id: Invoice identifier

        Returns:
            Invoice data

        Raises:
            InvoicesToolError: On any API or network error
        """
        endpoint = f"/api/v1/invoices/{invoice_id}"
        params = {"business_id": business_id}
        logger.debug(f"Fetching invoice invoice_id={invoice_id} for business_id={business_id}")
        return await self._make_request("GET", endpoint, params=params)

    # Mutation operations - require explicit authorization
    # These should NEVER be called casually by an LLM

    async def create_invoice(
        self,
        business_id: str,
        invoice_data: dict,
        authorized_by: str,
    ) -> dict:
        """
        Create a new invoice. MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            invoice_data: Invoice fields (customer_id, items, amounts, dates, etc.)
            authorized_by: User ID who authorized this mutation

        Returns:
            Created invoice data

        Raises:
            InvoicesToolError: On any API or network error
        """
        endpoint = "/api/v1/invoices"
        payload = {
            "business_id": business_id,
            **invoice_data,
            "authorized_by": authorized_by,
        }
        logger.info(f"Creating invoice for business_id={business_id}, authorized_by={authorized_by}")
        return await self._make_request("POST", endpoint, json_data=payload)


# Convenience functions for direct use (create client per call)
async def list_invoices(
    business_id: str,
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    customer_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> list:
    """List invoices for a business."""
    async with InvoicesClient() as client:
        return await client.list_invoices(business_id, limit, offset, status, customer_id, date_from, date_to)


async def get_invoice(business_id: str, invoice_id: str) -> dict:
    """Get invoice details by ID."""
    async with InvoicesClient() as client:
        return await client.get_invoice(business_id, invoice_id)