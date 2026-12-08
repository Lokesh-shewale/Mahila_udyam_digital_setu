"""
Sales Tool for Mahila Udyam AI Engine.

Fetches sales data from backend APIs.

MISSING BACKEND CONTRACT:
Sales data endpoint required.

Known backend endpoints (not confirmed for sales):
- GET /api/v1/orders
- GET /api/v1/dashboard
- GET /api/v1/payments

Do not assume these represent sales data.
"""


class SalesToolError(Exception):
    """Raised when sales tool cannot fetch data due to missing backend contract."""
    pass


async def get_sales_summary(business_id: str, period: str = "30d") -> dict:
    """
    Get sales summary for a business.

    Args:
        business_id: Business identifier
        period: Time period (e.g., "30d", "7d", "90d")

    Returns:
        Sales summary data

    Raises:
        SalesToolError: If backend sales endpoint is not available
    """
    raise SalesToolError(
        "MISSING BACKEND CONTRACT: Sales data endpoint required. "
        "No confirmed /sales endpoint in backend API."
    )


async def get_sales_trends(business_id: str, period: str = "30d") -> dict:
    """
    Get sales trends for a business.

    Args:
        business_id: Business identifier
        period: Time period (e.g., "30d", "7d", "90d")

    Returns:
        Sales trends data

    Raises:
        SalesToolError: If backend sales endpoint is not available
    """
    raise SalesToolError(
        "MISSING BACKEND CONTRACT: Sales data endpoint required. "
        "No confirmed /sales endpoint in backend API."
    )


async def get_product_sales(business_id: str, period: str = "30d", limit: int = 10) -> list:
    """
    Get product-level sales for a business.

    Args:
        business_id: Business identifier
        period: Time period (e.g., "30d", "7d", "90d")
        limit: Maximum number of products to return

    Returns:
        List of product sales data

    Raises:
        SalesToolError: If backend sales endpoint is not available
    """
    raise SalesToolError(
        "MISSING BACKEND CONTRACT: Sales data endpoint required. "
        "No confirmed /sales endpoint in backend API."
    )
