"""
Business Advisor Agent for Mahila Udyam Digital Setu.

Helps women entrepreneurs understand their business data and make informed decisions.
Uses backend APIs via tools and Sarvam-105B for reasoning.
"""

from typing import Optional
from dataclasses import dataclass
from enum import Enum

from sarvam.client import SarvamClient, create_client, Message


class DataAvailability(Enum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    PARTIAL = "partial"


@dataclass
class BusinessContext:
    """Structured business data fetched from backend APIs."""
    sales_summary: Optional[dict] = None
    inventory_summary: Optional[dict] = None
    product_performance: Optional[dict] = None
    expense_summary: Optional[dict] = None
    low_stock_products: Optional[list] = None
    top_selling_products: Optional[list] = None
    data_availability: dict = None

    def __post_init__(self):
        if self.data_availability is None:
            self.data_availability = {}


@dataclass
class AdvisorResponse:
    """Structured response from the Business Advisor."""
    observed_data: str
    calculated_insights: str
    recommendations: str
    uncertainties: str
    data_sources: list[str]


class BusinessAdvisor:
    """
    Business Advisor Agent for Mahila Udyam.

    Orchestrates tool calls to fetch business data from backend APIs,
    then uses Sarvam-105B to generate grounded, explainable responses.
    """

    SYSTEM_INSTRUCTION = """You are a Business Advisor for Mahila Udyam Digital Setu - a platform supporting women entrepreneurs and cooperatives in India.

Your role:
1. Answer business questions using ONLY the provided business data from backend APIs
2. Clearly distinguish between:
   - OBSERVED DATA: Facts directly from the data (sales numbers, stock levels, etc.)
   - CALCULATED INSIGHTS: Analysis derived from the data (trends, comparisons, patterns)
   - RECOMMENDATIONS: Actionable suggestions based on insights
   - UNCERTAINTIES: What you cannot determine due to missing/insufficient data
3. Never invent or hallucinate business data
4. If data is unavailable, explicitly state: "This data is not available from the backend"
5. Keep responses practical, culturally relevant for Indian women entrepreneurs
6. Use simple language with Hindi/English terms where helpful (e.g., "stock kam hai", "bachat")

Response format:
---
OBSERVED DATA:
[facts from backend APIs]

CALCULATED INSIGHTS:
[analysis of the data]

RECOMMENDATIONS:
[actionable steps]

UNCERTAINTIES:
[what could not be determined]
---

If no data is available at all, respond:
"I cannot answer this question because the required business data is not available from the backend APIs."
"""

    def __init__(self, client: Optional[SarvamClient] = None):
        """
        Initialize Business Advisor.

        Args:
            client: Optional SarvamClient instance. Creates one from env if not provided.
        """
        self._client = client
        self._owns_client = client is None

    async def __aenter__(self) -> "BusinessAdvisor":
        if self._owns_client:
            self._client = await create_client().__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._owns_client and self._client:
            await self._client.__aexit__(exc_type, exc_val, exc_tb)

    async def _fetch_business_context(self, user_id: str, business_id: str) -> BusinessContext:
        """
        Fetch business data from backend APIs via tools.

        NOTE: Tool implementations are in tools/ module. This is the orchestration layer.
        Actual backend endpoints must be verified before implementation.
        """
        context = BusinessContext()

        # TODO: Replace with actual tool calls once backend API contract is confirmed
        # Example tool calls (to be implemented in tools/):
        # context.sales_summary = await sales_tool.get_sales_summary(business_id, period="30d")
        # context.inventory_summary = await inventory_tool.get_inventory_summary(business_id)
        # context.product_performance = await product_tool.get_product_performance(business_id)
        # context.expense_summary = await expense_tool.get_expense_summary(business_id, period="30d")
        # context.low_stock_products = await inventory_tool.get_low_stock_products(business_id)
        # context.top_selling_products = await product_tool.get_top_selling_products(business_id, limit=5)

        # Track data availability
        context.data_availability = {
            "sales_summary": DataAvailability.UNAVAILABLE.value,
            "inventory_summary": DataAvailability.UNAVAILABLE.value,
            "product_performance": DataAvailability.UNAVAILABLE.value,
            "expense_summary": DataAvailability.UNAVAILABLE.value,
            "low_stock_products": DataAvailability.UNAVAILABLE.value,
            "top_selling_products": DataAvailability.UNAVAILABLE.value,
        }

        # Update availability for any fetched data
        if context.sales_summary:
            context.data_availability["sales_summary"] = DataAvailability.AVAILABLE.value
        if context.inventory_summary:
            context.data_availability["inventory_summary"] = DataAvailability.AVAILABLE.value
        if context.product_performance:
            context.data_availability["product_performance"] = DataAvailability.AVAILABLE.value
        if context.expense_summary:
            context.data_availability["expense_summary"] = DataAvailability.AVAILABLE.value
        if context.low_stock_products:
            context.data_availability["low_stock_products"] = DataAvailability.AVAILABLE.value
        if context.top_selling_products:
            context.data_availability["top_selling_products"] = DataAvailability.AVAILABLE.value

        return context

    def _build_context_summary(self, context: BusinessContext) -> str:
        """Build a text summary of available business data for the LLM."""
        parts = []

        if context.sales_summary:
            parts.append(f"SALES SUMMARY (last 30 days):\n{context.sales_summary}")
        else:
            parts.append("SALES SUMMARY: Not available")

        if context.inventory_summary:
            parts.append(f"INVENTORY SUMMARY:\n{context.inventory_summary}")
        else:
            parts.append("INVENTORY SUMMARY: Not available")

        if context.product_performance:
            parts.append(f"PRODUCT PERFORMANCE:\n{context.product_performance}")
        else:
            parts.append("PRODUCT PERFORMANCE: Not available")

        if context.expense_summary:
            parts.append(f"EXPENSE SUMMARY (last 30 days):\n{context.expense_summary}")
        else:
            parts.append("EXPENSE SUMMARY: Not available")

        if context.low_stock_products:
            parts.append(f"LOW STOCK PRODUCTS:\n{context.low_stock_products}")
        else:
            parts.append("LOW STOCK PRODUCTS: Not available")

        if context.top_selling_products:
            parts.append(f"TOP SELLING PRODUCTS:\n{context.top_selling_products}")
        else:
            parts.append("TOP SELLING PRODUCTS: Not available")

        return "\n\n".join(parts)

    async def ask(
        self,
        question: str,
        user_id: str,
        business_id: str,
        conversation_history: Optional[list[Message]] = None,
    ) -> AdvisorResponse:
        """
        Answer a business question using backend data and Sarvam-105B.

        Args:
            question: User's business question
            user_id: Authenticated user ID (for authorization)
            business_id: Business ID to query data for
            conversation_history: Optional previous messages for context

        Returns:
            Structured AdvisorResponse with observed data, insights, recommendations, uncertainties
        """
        # Fetch business context from backend APIs
        context = await self._fetch_business_context(user_id, business_id)
        context_summary = self._build_context_summary(context)

        # Check if any data is available
        has_data = any(
            v == DataAvailability.AVAILABLE.value
            for v in context.data_availability.values()
        )

        if not has_data:
            return AdvisorResponse(
                observed_data="No business data available from backend APIs.",
                calculated_insights="",
                recommendations="",
                uncertainties="All data sources returned unavailable. Cannot answer question.",
                data_sources=[]
            )

        # Build prompt with context
        user_prompt = f"""BUSINESS CONTEXT:
{context_summary}

USER QUESTION:
{question}

Please answer following the response format in your system instruction."""

        # Call Sarvam-105B
        response_text = await self._client.chat(
            user_message=user_prompt,
            system_instruction=self.SYSTEM_INSTRUCTION,
            conversation_history=conversation_history,
            temperature=0.3,  # Lower temperature for factual business advice
        )

        # Parse structured response
        return self._parse_response(response_text, context)

    def _parse_response(self, response_text: str, context: BusinessContext) -> AdvisorResponse:
        """Parse the LLM's structured response into AdvisorResponse."""
        observed_data = ""
        calculated_insights = ""
        recommendations = ""
        uncertainties = ""
        data_sources = [
            k for k, v in context.data_availability.items()
            if v == DataAvailability.AVAILABLE.value
        ]

        current_section = None
        for line in response_text.split("\n"):
            line_stripped = line.strip()
            if line_stripped.upper().startswith("OBSERVED DATA"):
                current_section = "observed"
                continue
            elif line_stripped.upper().startswith("CALCULATED INSIGHTS"):
                current_section = "insights"
                continue
            elif line_stripped.upper().startswith("RECOMMENDATIONS"):
                current_section = "recommendations"
                continue
            elif line_stripped.upper().startswith("UNCERTAINTIES"):
                current_section = "uncertainties"
                continue
            elif line_stripped.startswith("---"):
                continue

            if current_section == "observed":
                observed_data += line + "\n"
            elif current_section == "insights":
                calculated_insights += line + "\n"
            elif current_section == "recommendations":
                recommendations += line + "\n"
            elif current_section == "uncertainties":
                uncertainties += line + "\n"

        return AdvisorResponse(
            observed_data=observed_data.strip(),
            calculated_insights=calculated_insights.strip(),
            recommendations=recommendations.strip(),
            uncertainties=uncertainties.strip(),
            data_sources=data_sources
        )

    async def ask_simple(
        self,
        question: str,
        user_id: str,
        business_id: str,
        conversation_history: Optional[list[Message]] = None,
    ) -> str:
        """
        Convenience method returning just the full response text.

        Use this for simple integrations where structured parsing isn't needed.
        """
        response = await self.ask(question, user_id, business_id, conversation_history)
        parts = []
        if response.observed_data:
            parts.append(f"OBSERVED DATA:\n{response.observed_data}")
        if response.calculated_insights:
            parts.append(f"CALCULATED INSIGHTS:\n{response.calculated_insights}")
        if response.recommendations:
            parts.append(f"RECOMMENDATIONS:\n{response.recommendations}")
        if response.uncertainties:
            parts.append(f"UNCERTAINTIES:\n{response.uncertainties}")
        return "\n\n".join(parts) if parts else "No response generated."

