"""
Expenses Tool for Mahila Udyam AI Engine.

Fetches expense data from backend APIs.

MISSING BACKEND CONTRACT:
Expense data endpoint required.

Known backend endpoints (not confirmed for expenses):
- GET /api/v1/orders
- GET /api/v1/dashboard
- GET /api/v1/payments

Do not assume these represent expense data.
"""


class ExpensesToolError(Exception):
    """Raised when expenses tool cannot fetch data due to missing backend contract."""
    pass


async def get_expense_summary(business_id: str, period: str = "30d") -> dict:
    """
    Get expense summary for a business.

    Args:
        business_id: Business identifier
        period: Time period (e.g., "30d", "7d", "90d")

    Returns:
        Expense summary data

    Raises:
        ExpensesToolError: If backend expense endpoint is not available
    """
    raise ExpensesToolError(
        "MISSING BACKEND CONTRACT: Expense data endpoint required. "
        "No confirmed /expenses endpoint in backend API."
    )


async def get_expense_trends(business_id: str, period: str = "30d") -> dict:
    """
    Get expense trends for a business.

    Args:
        business_id: Business identifier
        period: Time period (e.g., "30d", "7d", "90d")

    Returns:
        Expense trends data

    Raises:
        ExpensesToolError: If backend expense endpoint is not available
    """
    raise ExpensesToolError(
        "MISSING BACKEND CONTRACT: Expense data endpoint required. "
        "No confirmed /expenses endpoint in backend API."
    )


async def get_expense_categories(business_id: str, period: str = "30d") -> list:
    """
    Get expense breakdown by category for a business.

    Args:
        business_id: Business identifier
        period: Time period (e.g., "30d", "7d", "90d")

    Returns:
        List of expense category data

    Raises:
        ExpensesToolError: If backend expense endpoint is not available
    """
    raise ExpensesToolError(
        "MISSING BACKEND CONTRACT: Expense data endpoint required. "
        "No confirmed /expenses endpoint in backend API."
    )