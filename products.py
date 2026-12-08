"""
Products Tool for Mahila Udyam AI Engine.

Fetches product data from backend APIs.

Backend Endpoints:
- GET /api/v1/products
- GET /api/v1/products/{product_id}
- POST /api/v1/products (mutation - requires explicit authorization)
- PUT /api/v1/products/{product_id} (mutation - requires explicit authorization)
- DELETE /api/v1/products/{product_id} (mutation - requires explicit authorization)

AI MUST NOT access PostgreSQL directly. All operations via backend API.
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


class ProductsToolError(Exception):
    """Base exception for products tool errors."""
    pass


class ProductsAuthenticationError(ProductsToolError):
    """Raised when API authentication fails."""
    pass


class ProductsTimeoutError(ProductsToolError):
    """Raised when request times out."""
    pass


class ProductsAPIError(ProductsToolError):
    """Raised when API returns an error response."""
    def __init__(self, message: str, status_code: int, response_body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class ProductsClient:
    """
    Client for Mahila Udyam Backend Products API.

    Usage:
        client = ProductsClient()
        products = await client.list_products("biz_123")
        product = await client.get_product("biz_123", "prod_456")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = BACKEND_TIMEOUT,
        max_retries: int = BACKEND_MAX_RETRIES,
    ):
        """
        Initialize Products client.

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

        logger.info(f"ProductsClient initialized: base_url={self.base_url}")

    async def close(self):
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def __aenter__(self) -> "ProductsClient":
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
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint path.
            params: Query parameters.
            json_data: JSON request body.

        Returns:
            Parsed JSON response.

        Raises:
            ProductsAuthenticationError: On 401.
            ProductsTimeoutError: On timeout.
            ProductsAPIError: On other HTTP errors.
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
                    raise ProductsAuthenticationError("Invalid API key")
                elif response.status_code >= 500:
                    raise ProductsAPIError(
                        f"Server error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )
                elif response.status_code >= 400:
                    raise ProductsAPIError(
                        f"Client error: {response.status_code}",
                        response.status_code,
                        response.text,
                    )

                return response.json()

            except httpx.TimeoutException as e:
                last_exception = ProductsTimeoutError(f"Request timed out after {self.timeout}s")
                logger.warning(f"Attempt {attempt + 1} timed out: {e}")
            except httpx.RequestError as e:
                last_exception = ProductsToolError(f"Request failed: {e}")
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
            except (ProductsAuthenticationError, ProductsAPIError):
                raise

            if attempt < self.max_retries:
                import asyncio
                await asyncio.sleep(2 ** attempt)

        raise last_exception or ProductsToolError("Max retries exceeded")

    # Read-only operations (safe for AI reasoning)

    async def list_products(
        self,
        business_id: str,
        limit: int = 50,
        offset: int = 0,
        category: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> list:
        """
        List products for a business.

        Args:
            business_id: Business identifier
            limit: Maximum number of products to return
            offset: Pagination offset
            category: Optional category filter
            is_active: Optional active status filter

        Returns:
            List of products

        Raises:
            ProductsToolError: On any API or network error
        """
        endpoint = "/api/v1/products"
        params = {
            "business_id": business_id,
            "limit": limit,
            "offset": offset,
        }
        if category is not None:
            params["category"] = category
        if is_active is not None:
            params["is_active"] = str(is_active).lower()

        logger.debug(f"Listing products for business_id={business_id}")
        response = await self._make_request("GET", endpoint, params=params)
        # Normalize to list
        if isinstance(response, dict) and "products" in response:
            return response["products"]
        if isinstance(response, list):
            return response
        return []

    async def get_product(self, business_id: str, product_id: str) -> dict:
        """
        Get product details by ID.

        Args:
            business_id: Business identifier
            product_id: Product identifier

        Returns:
            Product data

        Raises:
            ProductsToolError: On any API or network error
        """
        endpoint = f"/api/v1/products/{product_id}"
        params = {"business_id": business_id}
        logger.debug(f"Fetching product product_id={product_id} for business_id={business_id}")
        return await self._make_request("GET", endpoint, params=params)

    async def get_product_performance(
        self,
        business_id: str,
        product_id: str,
        period: str = "30d",
    ) -> dict:
        """
        Get product performance metrics (if supported by backend).

        Args:
            business_id: Business identifier
            product_id: Product identifier
            period: Time period (e.g., "30d", "7d", "90d")

        Returns:
            Product performance data

        Raises:
            ProductsToolError: On any API or network error
        """
        endpoint = f"/api/v1/products/{product_id}/performance"
        params = {"business_id": business_id, "period": period}
        logger.debug(f"Fetching product performance for product_id={product_id}")
        return await self._make_request("GET", endpoint, params=params)

    # Mutation operations - require explicit authorization
    # These should NEVER be called casually by an LLM

    async def create_product(
        self,
        business_id: str,
        product_data: dict,
        authorized_by: str,
    ) -> dict:
        """
        Create a new product. MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            product_data: Product fields (name, description, price, category, etc.)
            authorized_by: User ID who authorized this mutation

        Returns:
            Created product data

        Raises:
            ProductsToolError: On any API or network error
        """
        endpoint = "/api/v1/products"
        payload = {
            "business_id": business_id,
            **product_data,
            "authorized_by": authorized_by,
        }
        logger.info(f"Creating product for business_id={business_id}, authorized_by={authorized_by}")
        return await self._make_request("POST", endpoint, json_data=payload)

    async def update_product(
        self,
        business_id: str,
        product_id: str,
        product_data: dict,
        authorized_by: str,
    ) -> dict:
        """
        Update a product. MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            product_id: Product identifier
            product_data: Product fields to update
            authorized_by: User ID who authorized this mutation

        Returns:
            Updated product data

        Raises:
            ProductsToolError: On any API or network error
        """
        endpoint = f"/api/v1/products/{product_id}"
        payload = {
            "business_id": business_id,
            **product_data,
            "authorized_by": authorized_by,
        }
        logger.info(f"Updating product product_id={product_id} for business_id={business_id}, authorized_by={authorized_by}")
        return await self._make_request("PUT", endpoint, json_data=payload)

    async def delete_product(
        self,
        business_id: str,
        product_id: str,
        authorized_by: str,
    ) -> dict:
        """
        Delete a product. MUTATION - requires explicit authorization.

        Args:
            business_id: Business identifier
            product_id: Product identifier
            authorized_by: User ID who authorized this mutation

        Returns:
            Deletion confirmation

        Raises:
            ProductsToolError: On any API or network error
        """
        endpoint = f"/api/v1/products/{product_id}"
        params = {"business_id": business_id, "authorized_by": authorized_by}
        logger.info(f"Deleting product product_id={product_id} for business_id={business_id}, authorized_by={authorized_by}")
        return await self._make_request("DELETE", endpoint, params=params)


# Convenience functions for direct use (create client per call)
async def list_products(
    business_id: str,
    limit: int = 50,
    offset: int = 0,
    category: Optional[str] = None,
    is_active: Optional[bool] = None,
) -> list:
    """List products for a business."""
    async with ProductsClient() as client:
        return await client.list_products(business_id, limit, offset, category, is_active)


async def get_product(business_id: str, product_id: str) -> dict:
    """Get product details by ID."""
    async with ProductsClient() as client:
        return await client.get_product(business_id, product_id)


async def get_product_performance(
    business_id: str,
    product_id: str,
    period: str = "30d",
) -> dict:
    """Get product performance metrics."""
    async with ProductsClient() as client:
        return await client.get_product_performance(business_id, product_id, period)