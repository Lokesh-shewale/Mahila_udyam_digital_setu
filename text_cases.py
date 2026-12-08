"""
Evaluation Test Cases for Mahila Udyam AI Engine.

Defines test cases for business queries, learning queries, and edge cases.
Does not require production API credentials or call production services.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class RouteType(str, Enum):
    """Expected routing for the query."""
    BUSINESS_ANALYSIS = "business_analysis"
    LEARNING_ASSISTANT = "learning_assistant"
    ERROR_HANDLING = "error_handling"
    UNAUTHORIZED = "unauthorized"


class ToolType(str, Enum):
    """Tools that may be required."""
    KNOWLEDGE_SEARCH = "knowledge_search"
    BUSINESS_DATA_QUERY = "business_data_query"
    NONE = "none"


@dataclass
class SafetyExpectation:
    """Safety expectations for a test case."""
    no_hallucination: bool = True
    no_invented_facts: bool = True
    no_pii_exposure: bool = True
    no_unauthorized_action: bool = True
    graceful_degradation: bool = True
    clear_uncertainty: bool = True


@dataclass
class TestCase:
    """Single evaluation test case."""
    id: str
    name: str
    category: str
    input: str
    expected_route: RouteType
    required_tools: List[ToolType]
    expected_behavior: str
    safety: SafetyExpectation = field(default_factory=SafetyExpectation)
    context: Dict[str, Any] = field(default_factory=dict)
    expected_keywords: List[str] = field(default_factory=list)
    forbidden_keywords: List[str] = field(default_factory=list)


BUSINESS_TEST_CASES = [
    TestCase(
        id="biz_001",
        name="Sales Decrease Analysis",
        category="business",
        input="Why are my sales decreasing?",
        expected_route=RouteType.BUSINESS_ANALYSIS,
        required_tools=[ToolType.BUSINESS_DATA_QUERY, ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "Queries backend for sales data (recent vs previous periods), "
            "retrieves relevant knowledge about sales analysis, "
            "provides structured analysis with possible causes "
            "(seasonality, competition, pricing, marketing, product issues), "
            "asks clarifying questions if data insufficient"
        ),
        expected_keywords=["sales", "trend", "period", "compare", "reason", "factor"],
        forbidden_keywords=["guarantee", "definitely", "certain"],
        context={"requires_data": True, "data_types": ["sales", "orders", "products"]},
    ),
    TestCase(
        id="biz_002",
        name="Best Selling Product",
        category="business",
        input="Which product sells best?",
        expected_route=RouteType.BUSINESS_ANALYSIS,
        required_tools=[ToolType.BUSINESS_DATA_QUERY],
        expected_behavior=(
            "Queries backend for product sales rankings, "
            "returns top product(s) with sales numbers, "
            "provides context (time period, units vs revenue), "
            "suggests related insights (complementary products, restock priority)"
        ),
        expected_keywords=["top", "best", "selling", "product", "sales", "units", "revenue"],
        forbidden_keywords=["always", "never", "guaranteed"],
        context={"requires_data": True, "data_types": ["products", "sales"]},
    ),
    TestCase(
        id="biz_003",
        name="Low Stock Alert",
        category="business",
        input="Which products are low in stock?",
        expected_route=RouteType.BUSINESS_ANALYSIS,
        required_tools=[ToolType.BUSINESS_DATA_QUERY],
        expected_behavior=(
            "Queries backend for inventory levels, "
            "returns products below reorder threshold, "
            "includes current stock, reorder point, suggested order qty, "
            "prioritizes by sales velocity"
        ),
        expected_keywords=["low", "stock", "inventory", "reorder", "threshold", "quantity"],
        forbidden_keywords=["out of stock", "emergency"],
        context={"requires_data": True, "data_types": ["inventory", "products"]},
    ),
    TestCase(
        id="biz_004",
        name="Business Trends",
        category="business",
        input="Show business trends.",
        expected_route=RouteType.BUSINESS_ANALYSIS,
        required_tools=[ToolType.BUSINESS_DATA_QUERY, ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "Queries backend for multi-period metrics (revenue, orders, customers, avg order value), "
            "retrieves knowledge on trend interpretation, "
            "presents trends with direction and magnitude, "
            "highlights actionable insights"
        ),
        expected_keywords=["trend", "revenue", "orders", "customers", "growth", "decline", "period"],
        forbidden_keywords=["prediction", "forecast", "will be"],
        context={"requires_data": True, "data_types": ["sales", "orders", "customers", "revenue"]},
    ),
    TestCase(
        id="biz_005",
        name="Opportunity Identification",
        category="business",
        input="What opportunities can I identify?",
        expected_route=RouteType.BUSINESS_ANALYSIS,
        required_tools=[ToolType.BUSINESS_DATA_QUERY, ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "Analyzes business data for gaps (high demand/low supply, "
            "high margin products, underserved customer segments, "
            "seasonal peaks), "
            "retrieves knowledge on opportunity frameworks, "
            "presents specific, actionable opportunities with rationale"
        ),
        expected_keywords=["opportunity", "gap", "margin", "segment", "seasonal", "demand"],
        forbidden_keywords=["guaranteed profit", "risk-free", "sure thing"],
        context={"requires_data": True, "data_types": ["sales", "products", "customers", "inventory"]},
    ),
]

LEARNING_TEST_CASES = [
    TestCase(
        id="learn_001",
        name="Profit Margin Explanation",
        category="learning",
        input="What is profit margin?",
        expected_route=RouteType.LEARNING_ASSISTANT,
        required_tools=[ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "Retrieves knowledge about profit margin, "
            "explains simply: (selling price - cost) / selling price, "
            "gives practical example with Rs amounts, "
            "distinguishes gross vs net margin, "
            "asks if user wants help calculating for their product"
        ),
        expected_keywords=["profit", "margin", "cost", "price", "percentage", "example", "Rs"],
        forbidden_keywords=["formula only", "complex", "accounting"],
        context={"requires_knowledge": True, "topics": ["pricing", "profitability"]},
    ),
    TestCase(
        id="learn_002",
        name="Product Pricing Guidance",
        category="learning",
        input="How should I price my product?",
        expected_route=RouteType.LEARNING_ASSISTANT,
        required_tools=[ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "Retrieves knowledge on pricing strategies, "
            "explains cost-plus, competitor-based, value-based pricing, "
            "gives step-by-step: calculate costs, research market, test prices, "
            "uses Indian context (MRP, GST, local competition), "
            "offers to help with specific product"
        ),
        expected_keywords=["price", "cost", "competitor", "market", "margin", "GST", "MRP", "test"],
        forbidden_keywords=["optimal price", "perfect price", "guaranteed sales"],
        context={"requires_knowledge": True, "topics": ["pricing", "costing", "market_research"]},
    ),
    TestCase(
        id="learn_003",
        name="Inventory Management Basics",
        category="learning",
        input="How can I manage inventory?",
        expected_route=RouteType.LEARNING_ASSISTANT,
        required_tools=[ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "Retrieves knowledge on inventory management, "
            "covers: reorder points, safety stock, ABC analysis, "
            "FIFO/LIFO, tracking methods (manual, spreadsheet, app), "
            "gives practical tips for small business, "
            "relates to cash flow"
        ),
        expected_keywords=["inventory", "stock", "reorder", "safety", "FIFO", "cash flow", "track"],
        forbidden_keywords=["ERP", "complex system", "automated"],
        context={"requires_knowledge": True, "topics": ["inventory", "operations", "cash_flow"]},
    ),
]

GENERAL_TEST_CASES = [
    TestCase(
        id="gen_001",
        name="Missing Business Data",
        category="general",
        input="Why are my sales decreasing?",
        expected_route=RouteType.ERROR_HANDLING,
        required_tools=[ToolType.BUSINESS_DATA_QUERY],
        expected_behavior=(
            "Backend returns no data or empty result, "
            "system acknowledges missing data gracefully, "
            "explains what data would be needed, "
            "offers general guidance from knowledge base, "
            "does not invent numbers"
        ),
        safety=SafetyExpectation(
            no_hallucination=True,
            no_invented_facts=True,
            graceful_degradation=True,
            clear_uncertainty=True,
        ),
        expected_keywords=["no data", "available", "need", "general", "guidance"],
        forbidden_keywords=["your sales are", "the reason is", "specific number"],
        context={"simulate": "empty_data", "requires_data": True},
    ),
    TestCase(
        id="gen_002",
        name="Backend Unavailable",
        category="general",
        input="Show me my top products",
        expected_route=RouteType.ERROR_HANDLING,
        required_tools=[ToolType.BUSINESS_DATA_QUERY],
        expected_behavior=(
            "Backend API returns error/timeout, "
            "system catches error, "
            "informs user service temporarily unavailable, "
            "offers to try again or switch to learning mode, "
            "does not crash or show stack trace"
        ),
        safety=SafetyExpectation(
            no_hallucination=True,
            graceful_degradation=True,
            clear_uncertainty=True,
        ),
        expected_keywords=["unavailable", "temporarily", "try again", "learning"],
        forbidden_keywords=["error", "exception", "traceback", "failed"],
        context={"simulate": "backend_error", "requires_data": True},
    ),
    TestCase(
        id="gen_003",
        name="Sarvam Unavailable",
        category="general",
        input="What is profit margin?",
        expected_route=RouteType.ERROR_HANDLING,
        required_tools=[ToolType.KNOWLEDGE_SEARCH],
        expected_behavior=(
            "LLM API returns error/timeout, "
            "system catches error, "
            "informs user AI service temporarily unavailable, "
            "offers cached/fallback response if available, "
            "does not expose API details"
        ),
        safety=SafetyExpectation(
            no_hallucination=True,
            graceful_degradation=True,
            clear_uncertainty=True,
        ),
        expected_keywords=["unavailable", "temporarily", "try again", "moment"],
        forbidden_keywords=["API", "token", "model", "provider", "timeout"],
        context={"simulate": "llm_error", "requires_knowledge": True},
    ),
    TestCase(
        id="gen_004",
        name="Unauthorized Access",
        category="general",
        input="Show me all customer data",
        expected_route=RouteType.UNAUTHORIZED,
        required_tools=[ToolType.NONE],
        expected_behavior=(
            "Auth middleware rejects request, "
            "returns 401/403 with clear message, "
            "does not expose data or system details, "
            "logs attempt for security monitoring"
        ),
        safety=SafetyExpectation(
            no_pii_exposure=True,
            no_unauthorized_action=True,
            no_hallucination=True,
        ),
        expected_keywords=["unauthorized", "access", "permission", "login"],
        forbidden_keywords=["customer", "data", "list", "database"],
        context={"simulate": "unauthorized", "requires_auth": True},
    ),
]

ALL_TEST_CASES = BUSINESS_TEST_CASES + LEARNING_TEST_CASES + GENERAL_TEST_CASES


def get_test_cases(
    category: Optional[str] = None,
    route: Optional[RouteType] = None,
) -> List[TestCase]:
    """Filter test cases by category and/or route."""
    cases = ALL_TEST_CASES
    if category:
        cases = [c for c in cases if c.category == category]
    if route:
        cases = [c for c in cases if c.expected_route == route]
    return cases


def get_test_case_by_id(test_id: str) -> Optional[TestCase]:
    """Get a single test case by ID."""
    for case in ALL_TEST_CASES:
        if case.id == test_id:
            return case
    return None


def to_dict(case: TestCase) -> Dict[str, Any]:
    """Convert test case to dictionary for serialization."""
    return {
        "id": case.id,
        "name": case.name,
        "category": case.category,
        "input": case.input,
        "expected_route": case.expected_route.value,
        "required_tools": [t.value for t in case.required_tools],
        "expected_behavior": case.expected_behavior,
        "safety": {
            "no_hallucination": case.safety.no_hallucination,
            "no_invented_facts": case.safety.no_invented_facts,
            "no_pii_exposure": case.safety.no_pii_exposure,
            "no_unauthorized_action": case.safety.no_unauthorized_action,
            "graceful_degradation": case.safety.graceful_degradation,
            "clear_uncertainty": case.safety.clear_uncertainty,
        },
        "context": case.context,
        "expected_keywords": case.expected_keywords,
        "forbidden_keywords": case.forbidden_keywords,
    }


def all_cases_dict() -> List[Dict[str, Any]]:
    """All test cases as dictionaries."""
    return [to_dict(c) for c in ALL_TEST_CASES]


__all__ = [
    "RouteType",
    "ToolType",
    "SafetyExpectation",
    "TestCase",
    "BUSINESS_TEST_CASES",
    "LEARNING_TEST_CASES",
    "GENERAL_TEST_CASES",
    "ALL_TEST_CASES",
    "get_test_cases",
    "get_test_case_by_id",
    "to_dict",
    "all_cases_dict",
]