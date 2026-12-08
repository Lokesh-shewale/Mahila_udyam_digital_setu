"""
Inventory Tool for Mahila Udyam AI Engine.

Fetches inventory data from backend APIs.

Backend Endpoints:
- GET /api/v1/inventory/current
- GET /api/v1/inventory/low-stock
- GET /api/v1/inventory/history
- GET /api/v1/inventory/history/{product_id}
- POST /api/v1/inventory/stock-in (mutation - requires explicit authorization)
- POST /api/v1/inventory/stock-out (mutation - requires explicit authorization)
- POST /api/v1/inventory/adjust (mutation - requires explicit authorization)

AI MUST NOT access PostgreSQL directly. All operations via backend API.
"""

import os
import logging
from typing import Optional
from dataclasses import dataclass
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


class InventoryToolError(Exception):
    """Base exception for inventory tool errors."""
    pass


class InventoryAuthenticationError(InventoryToolError):
    """Raised when API authentication fails."""
    pass


class InventoryTimeoutError(InventoryToolError):
    """Raised when request times out."""
    pass


class InventoryAPIError(InventoryToolError):
    """Raised when API returns an error response."""
    def __init__(self, message: str, status_code: int, response_body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class InventoryClient:
    """
    Client for Mahila Udyam Backend Inventory API.

    Usage:
        client = InventoryClient()
        inventory = await client.get_current_inventory("biz_123")
        low_stock = await client.get_low_stock_products("biz_123")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = BACKEND_TIMEOUT,
        max_retries: int = BACKEND_MAX_RETRIES,
    ):
        """
        Initialize Inventory client.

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

        logger.info(f"InventoryClient initialized: base_url={self.base_url}")

    async def close(self):
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "InventoryClient":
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
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path.
            params: Query parameters.
            json_data: JSON request body.

        Returns:
            Parsed JSON response.

        Raises:
            InventoryAuthenticationError: On 401.
            InventoryTimeoutError: On timeout.
            InventoryAPIError: On other HTTP errors.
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
                    raise InventoryAuthenticationError("Invalid API key")
                elif response.status_code >= 500:
                    raise InventoryAPIError(
                        f"Server error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )
                elif response.status_code >= 400:
                    raise InventoryAPIError(
                        f"Client error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )

                return response.json()

            except httpx.TimeoutException as e:
                last_exception = InventoryTimeoutError(f"Request timed out after {self.timeout}s")
                logger.warning(f"Attempt {attempt + 1} timed out: {e}")
            except httpx.RequestError as e:
                last_exception = InventoryToolError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
            except (InventoryAuthenticationError, InventoryAPIError):
                raise

            if attempt < self.max_retries:
                import asyncio
                await asyncio.sleep(2 ** attempt)

        raise last_exception or InventoryToolError("Max retries exceeded")

    async def get_current_inventory(self, business_id: str) -> dict:
        """
        Get current inventory for a business.

        Args:
            business_id: Business identifier

        Returns:
            Current inventory data from backend

        Raises:
            InventoryToolError: On any API or network error
        """
        endpoint = "/api/v1/inventory/current"
        params = {"business_id": business_id}
        logger.debug(f"Fetching current inventory for business_id={business_id}")
        return await self._make_request("GET", endpoint, params=params)

    async def get_low_stock_products(self, business_id: str, threshold: Optional[int] = None) -> list:
        """
        Get low-stock products for a business.

        Args:
            business_id: Business identifier
            threshold: Optional stock threshold (uses backend default if not provided)

        Returns:
            List of low-stock products

        Raises:
            InventoryToolError: On any API or network error
        """
        endpoint = "/api/v1/inventory/low-stock"
        params = {"business_id": business_id}
        if threshold is not None:
            params["threshold"] = threshold
        logger.debug(f"Fetching low-stock products for business_id={business_id}")
        response = await self._make_request("GET", endpoint, params=params)
        # Normalize to list
        if isinstance(response, dict) and "products" in response:
            return response["products"]
        if isinstance(response, list):
            return response
        return []

    async def get_inventory_history(
        self,
        business_id: str,
        product_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> dict:
        """
        Get inventory history/stock movements for a business.

        Args:
            business_id: Business identifier
            product_id: Optional product identifier to filter history
            limit: Maximum number of records to return
            offset: Pagination offset

        Returns:
            Inventory history data

        Raises:
            InventoryToolError: On any API or network error
        """
        if product_id:
            endpoint = f"/api/v1/inventory/history/{product_id}"
        else:
            endpoint = "/api/v1/inventory/history"

        params = {
            "business_id": business_id,
            "limit": limit,
            "offset": offset,
        }
        logger.debug(f"Fetching inventory history for business_id={business_id}, product_id={product_id}")
        return await self._make_request("GET", endpoint, params=params)

    # Mutation operations - require explicit authorization
    # These should NEVER be called casually by an LLM

    async def stock_in(
        self,
        business_id: str,
        product_id: str,
        quantity: int,
        reason: str,
        authorized_by: str,
    ) -> dict:
        """
        Record stock-in (restock). MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            product_id: Product identifier
            quantity: Quantity to add
            reason: Reason for stock-in
            authorized_by: User ID who authorized this mutation

        Returns:
            Updated inventory record

        Raises:
            InventoryToolError: On any API or network error
        """
        endpoint = "/api/v1/inventory/stock-in"
        payload = {
            "business_id": business_id,
            "product_id": product_id,
            "quantity": quantity,
            "reason": reason,
            "authorized_by": authorized_by,
        }
        logger.info(f"Recording stock-in: business_id={business_id}, product_id={product_id}, qty={quantity}, authorized_by={authorized_by}")
        return await self._make_request("POST", endpoint, json_data=payload)

    async def stock_out(
        self,
        business_id: str,
        product_id: str,
        quantity: int,
        reason: str,
        authorized_by: str,
    ) -> dict:
        """
        Record stock-out (sale/consumption). MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            product_id: Product identifier
            quantity: Quantity to remove
            reason: Reason for stock-out
            authorized_by: User ID who authorized this mutation

        Returns:
            Updated inventory record

        Raises:
            InventoryToolError: On any API or network error
        """
        endpoint = "/api/v1/inventory/stock-out"
        payload = {
            "business_id": business_id,
            "product_id": product_id,
            "quantity": quantity,
            "reason": reason,
            "authorized_by": authorized_by,
        }
        logger.info(f"Recording stock-out: business_id={business_id}, product_id={product_id}, qty={quantity}, authorized_by={authorized_by}")
        return await self._make_request("POST", endpoint, json_data=payload)

    async def adjust_stock(
        self,
        business_id: str,
        product_id: str,
        new_quantity: int,
        reason: str,
        authorized_by: str,
    ) -> dict:
        """
        Adjust stock to a specific quantity. MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            product_id: Product identifier
            new_quantity: New absolute quantity
            reason: Reason for adjustment
            authorized_by: User ID who authorized this mutation

        Returns:
            Updated inventory record

        Raises:
            InventoryToolError: On any API or network error
        """
        endpoint = "/api/v1/inventory/adjust"
        payload = {
            "business_id": business_id,
            "product_id": product_id,
            "new_quantity": new_quantity,
            "reason": reason,
            "authorized_by": authorized_by,
        }
        logger.info(f"Adjusting stock: business_id={business_id}, product_id={product_id}, new_qty={new_quantity}, authorized_by={authorized_by}")
        return await self._make_request("POST", endpoint, json_data=payload)


# Convenience functions for direct use (create client per call)
async def get_current_inventory(business_id: str) -> dict:
    """Get current inventory for a business."""
    async with InventoryClient() as client:
        return await client.get_current_inventory(business_id)


async def get_low_stock_products(business_id: str, threshold: Optional[int] = None) -> list:
    """Get low-stock products for a business."""
    async with InventoryClient() as client:
        return await client.get_low_stock_products(business_id, threshold)


async def get_inventory_history(
    business_id: str,
    product_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> dict:
    """Get inventory history for a business."""
    async with InventoryClient() as client:
        return await client.get_inventory_history(business_id, product_id, limit, offset)