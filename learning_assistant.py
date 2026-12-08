"""
Learning Assistant Agent for Mahila Udyam AI Engine.

Helps women entrepreneurs/cooperative users understand practical business concepts
using Sarvam-105B LLM with optional RAG for project-specific knowledge.

Topics covered:
- business basics
- profit
- pricing
- inventory
- cash flow
- customers
- marketing
- digital payments
- entrepreneurship
- business planning
- financial literacy

Architecture:
User -> Learning Assistant -> RAG (when required) -> Relevant Context -> Sarvam-105B -> Simple Practical Explanation
"""

import os
import logging
from typing import Optional, List, Dict, Any, Literal
from dataclasses import dataclass, field
from enum import Enum
import asyncio

from sarvam.client import (
    SarvamClient,
    create_client,
    Message,
    SarvamError,
    SarvamAuthenticationError,
    SarvamRateLimitError,
    SarvamTimeoutError,
    SarvamAPIError,
    SarvamMalformedResponseError,
)

logger = logging.getLogger(__name__)


class Topic(str, Enum):
    """Supported learning topics."""
    BUSINESS_BASICS = "business_basics"
    PROFIT = "profit"
    PRICING = "pricing"
    INVENTORY = "inventory"
    CASH_FLOW = "cash_flow"
    CUSTOMERS = "customers"
    MARKETING = "marketing"
    DIGITAL_PAYMENTS = "digital_payments"
    ENTREPRENEURSHIP = "entrepreneurship"
    BUSINESS_PLANNING = "business_planning"
    FINANCIAL_LITERACY = "financial_literacy"


class ResponseType(str, Enum):
    """Types of response content."""
    FACT = "fact"
    EXAMPLE = "example"
    RECOMMENDATION = "recommendation"
    STEP_BY_STEP = "step_by_step"
    DEFINITION = "definition"
    WARNING = "warning"


@dataclass
class LearningResponse:
    """Structured response from the learning assistant."""
    topic: Topic
    explanation: str
    response_type: ResponseType
    examples: List[str] = field(default_factory=list)
    key_points: List[str] = field(default_factory=list)
    next_steps: List[str] = field(default_factory=list)
    related_topics: List[Topic] = field(default_factory=list)
    confidence: float = 1.0
    rag_context_used: bool = False
    disclaimer: Optional[str] = None

    def to_user_friendly(self) -> str:
        """Format as user-friendly structured response."""
        lines = []
        
        lines.append(f"## {self.topic.value.replace('_', ' ').title()}")
        lines.append("")
        lines.append(self.explanation)
        lines.append("")
        
        if self.examples:
            lines.append("### Examples")
            for i, ex in enumerate(self.examples, 1):
                lines.append(f"{i}. {ex}")
            lines.append("")
        
        if self.key_points:
            lines.append("### Key Points to Remember")
            for point in self.key_points:
                lines.append(f"• {point}")
            lines.append("")
        
        if self.next_steps:
            lines.append("### Next Steps")
            for i, step in enumerate(self.next_steps, 1):
                lines.append(f"{i}. {step}")
            lines.append("")
        
        if self.related_topics:
            lines.append("### Related Topics")
            for t in self.related_topics:
                lines.append(f"• {t.value.replace('_', ' ').title()}")
            lines.append("")
        
        if self.disclaimer:
            lines.append("---")
            lines.append(f"⚠️ **Note:** {self.disclaimer}")
        
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses."""
        return {
            "topic": self.topic.value,
            "explanation": self.explanation,
            "response_type": self.response_type.value,
            "examples": self.examples,
            "key_points": self.key_points,
            "next_steps": self.next_steps,
            "related_topics": [t.value for t in self.related_topics],
            "confidence": self.confidence,
            "rag_context_used": self.rag_context_used,
            "disclaimer": self.disclaimer,
        }


class LearningAssistant:
    """
    Learning Assistant Agent for women entrepreneurs.
    
    Explains business concepts simply using Indian context examples.
    Integrates with RAG for project-specific knowledge when needed.
    """
    
    SYSTEM_INSTRUCTION = """You are a Learning Assistant for Mahila Udyam - a platform supporting women entrepreneurs, SHGs, and cooperatives in India.

YOUR ROLE:
- Explain practical business concepts simply and clearly
- Use Hindi/English mix (Hinglish) when helpful for clarity
- Use examples from Indian context: SHGs, cooperatives, local markets, kirana stores, tailoring units, pickle/papad making, handicrafts
- Encourage questions and provide step-by-step guidance
- Distinguish clearly between FACTS, EXAMPLES, and RECOMMENDATIONS
- Never invent organization-specific information
- If you don't know something specific to Mahila Udyam, say so honestly

RESPONSE FORMAT:
Structure your response with these sections:
1. SIMPLE EXPLANATION - Core concept in plain language
2. PRACTICAL EXAMPLES - 2-3 real-world Indian examples
3. KEY POINTS - 3-5 bullet points to remember
4. NEXT STEPS - Actionable steps the user can take
5. RELATED TOPICS - Other concepts they might want to learn

TONE: Encouraging, practical, respectful, culturally aware.
LANGUAGE: Simple Hindi/English mix preferred. Avoid jargon. Define difficult terms."""

    TOPIC_SYSTEM_INSTRUCTIONS: Dict[Topic, str] = {
        Topic.BUSINESS_BASICS: """Focus on: what is a business, types of businesses (sole proprietorship, partnership, cooperative, company), basic terms (revenue, expense, profit, loss), registering a business in India.""",
        Topic.PROFIT: """Focus on: profit vs revenue, gross profit vs net profit, profit margin calculation, break-even point, reinvesting profit. Use examples like: selling 100 pickles at ₹50 each, cost ₹30 each.""",
        Topic.PRICING: """Focus on: cost-plus pricing, competitive pricing, value-based pricing, margin vs markup, psychological pricing. Examples: tailoring uniforms, handmade soaps, food products.""",
        Topic.INVENTORY: """Focus on: stock management, reorder point, FIFO/LIFO, dead stock, inventory turnover. Examples: raw materials for tailoring, finished pickles, packaging materials.""",
        Topic.CASH_FLOW: """Focus on: cash inflow vs outflow, cash flow statement, managing gaps, working capital cycle. Examples: paying weavers weekly, receiving bulk order payment after 30 days.""",
        Topic.CUSTOMERS: """Focus on: identifying target customers, customer needs, retention vs acquisition, feedback loops. Examples: local households, corporate gifting, online buyers, wholesale buyers.""",
        Topic.MARKETING: """Focus on: word-of-mouth, social media (WhatsApp, Instagram), local markets/melas, packaging/branding, pricing promotions. Low-cost strategies for SHGs.""",
        Topic.DIGITAL_PAYMENTS: """Focus on: UPI, QR codes, Payment Links, POS machines, GST implications, record-keeping. Safety tips for digital transactions.""",
        Topic.ENTREPRENEURSHIP: """Focus on: mindset, risk-taking, problem-solving, scaling, leadership in SHGs/cooperatives, women-specific challenges and strengths.""",
        Topic.BUSINESS_PLANNING: """Focus on: business model canvas, SWOT, financial projections, funding sources (MUDRA, SHG loans, grants), compliance basics.""",
        Topic.FINANCIAL_LITERACY: """Focus on: bookkeeping basics, bank accounts, savings, loans, interest, insurance, government schemes (PMJDY, PMMY, Stand-Up India).""",
    }

    def __init__(
        self,
        client: Optional[SarvamClient] = None,
        rag_client: Optional[Any] = None,
        default_temperature: float = 0.6,
        default_max_tokens: Optional[int] = 1500,
    ):
        """
        Initialize Learning Assistant.
        
        Args:
            client: SarvamClient instance. If None, creates from environment.
            rag_client: Optional RAG client for project-specific knowledge retrieval.
            default_temperature: LLM temperature for responses.
            default_max_tokens: Max tokens in response.
        """
        self.client = client
        self.rag_client = rag_client
        self.default_temperature = default_temperature
        self.default_max_tokens = default_max_tokens
        self._conversation_history: List[Message] = []
        self._own_client = client is None

    async def __aenter__(self) -> "LearningAssistant":
        if self._own_client and self.client is None:
            self.client = create_client()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._own_client and self.client:
            await self.client.close()

    def _get_system_instruction(self, topic: Optional[Topic] = None) -> str:
        """Build system instruction with topic-specific guidance."""
        instruction = self.SYSTEM_INSTRUCTION
        if topic and topic in self.TOPIC_SYSTEM_INSTRUCTIONS:
            instruction += "\n\nTOPIC FOCUS:\n" + self.TOPIC_SYSTEM_INSTRUCTIONS[topic]
        return instruction

    async def _retrieve_rag_context(self, query: str, topic: Optional[Topic] = None) -> Optional[str]:
        """
        Retrieve relevant context from RAG system.
        
        Args:
            query: User's question
            topic: Optional topic for filtering
            
        Returns:
            Relevant context string or None if RAG not available/no results
        """
        if not self.rag_client:
            return None
        
        try:
            if hasattr(self.rag_client, 'retrieve'):
                results = await self.rag_client.retrieve(query, topic=topic.value if topic else None, top_k=3)
            elif hasattr(self.rag_client, 'search'):
                results = await self.rag_client.search(query, filters={"topic": topic.value} if topic else None, limit=3)
            else:
                logger.warning("RAG client missing retrieve/search method")
                return None
            
            if results:
                context_parts = []
                for r in results:
                    content = r.get("content") or r.get("text") or str(r)
                    source = r.get("source") or r.get("metadata", {}).get("source", "Unknown")
                    context_parts.append(f"[Source: {source}]\n{content}")
                return "\n\n---\n\n".join(context_parts)
        except Exception as e:
            logger.warning(f"RAG retrieval failed: {e}")
        
        return None

    def _build_user_prompt(self, user_question: str, topic: Optional[Topic], rag_context: Optional[str]) -> str:
        """Build the user prompt with context."""
        parts = []
        
        if topic:
            parts.append(f"TOPIC: {topic.value.replace('_', ' ').title()}")
        
        if rag_context:
            parts.append(f"RELEVANT CONTEXT FROM MAHILA UDYAM KNOWLEDGE BASE:\n{rag_context}\n")
            parts.append("Use this context to give accurate, project-specific information. ")
            parts.append("If the context doesn't fully answer, supplement with general knowledge but note what's from context vs general.")
        
        parts.append(f"USER QUESTION: {user_question}")
        parts.append("")
        parts.append("Please respond in the structured format described in your instructions.")
        
        return "\n".join(parts)

    def _parse_response(self, llm_response: str, topic: Optional[Topic], rag_context_used: bool) -> LearningResponse:
        """
        Parse LLM response into structured LearningResponse.
        
        The LLM is instructed to use a specific format. We extract sections.
        """
        response_type = ResponseType.DEFINITION
        explanation = ""
        examples = []
        key_points = []
        next_steps = []
        related_topics = []
        disclaimer = None
        
        current_section = None
        lines = llm_response.split("\n")
        
        for line in lines:
            line_stripped = line.strip()
            lower_line = line_stripped.lower()
            
            if "simple explanation" in lower_line or "explanation" in lower_line == "explanation":
                current_section = "explanation"
                continue
            elif "practical example" in lower_line or "example" in lower_line:
                current_section = "examples"
                continue
            elif "key point" in lower_line:
                current_section = "key_points"
                continue
            elif "next step" in lower_line:
                current_section = "next_steps"
                continue
            elif "related topic" in lower_line:
                current_section = "related_topics"
                continue
            elif "note:" in lower_line or "disclaimer" in lower_line or "⚠️" in line_stripped:
                current_section = "disclaimer"
                continue
            
            if not line_stripped:
                continue
            
            if current_section == "explanation":
                explanation += line_stripped + " "
            elif current_section == "examples":
                if line_stripped.startswith(("1.", "2.", "3.", "•", "-", "*")):
                    examples.append(line_stripped.lstrip("123.•-* "))
            elif current_section == "key_points":
                if line_stripped.startswith(("•", "-", "*", "1.", "2.", "3.", "4.", "5.")):
                    key_points.append(line_stripped.lstrip("•-*12345. "))
            elif current_section == "next_steps":
                if line_stripped.startswith(("1.", "2.", "3.", "4.", "5.", "•", "-", "*")):
                    next_steps.append(line_stripped.lstrip("12345.•-* "))
            elif current_section == "related_topics":
                if line_stripped.startswith(("•", "-", "*", "1.", "2.", "3.")):
                    topic_text = line_stripped.lstrip("•-*123. ")
                    for t in Topic:
                        if t.value.replace("_", " ") in topic_text.lower():
                            related_topics.append(t)
                            break
            elif current_section == "disclaimer":
                disclaimer = (disclaimer + " " if disclaimer else "") + line_stripped
            elif not current_section and explanation == "":
                explanation += line_stripped + " "
        
        explanation = explanation.strip()
        if not explanation:
            explanation = llm_response[:500].strip()
        
        if not related_topics and topic:
            all_topics = list(Topic)
            idx = all_topics.index(topic) if topic in all_topics else 0
            related_topics = all_topics[max(0, idx-1):min(len(all_topics), idx+2)]
            related_topics = [t for t in related_topics if t != topic][:3]
        
        if rag_context_used:
            disclaimer = (disclaimer + " " if disclaimer else "") + "Some information sourced from Mahila Udyam knowledge base."
        
        confidence = 0.9 if rag_context_used else 0.75
        if "don't know" in explanation.lower() or "not sure" in explanation.lower():
            confidence = 0.4
            disclaimer = (disclaimer + " " if disclaimer else "") + "This topic may need expert consultation."
        
        return LearningResponse(
            topic=topic or Topic.BUSINESS_BASICS,
            explanation=explanation,
            response_type=response_type,
            examples=examples[:3],
            key_points=key_points[:5],
            next_steps=next_steps[:5],
            related_topics=related_topics[:3],
            confidence=confidence,
            rag_context_used=rag_context_used,
            disclaimer=disclaimer,
        )

    async def ask(
        self,
        question: str,
        topic: Optional[Topic] = None,
        use_rag: bool = True,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LearningResponse:
        """
        Ask a learning question and get a structured response.
        
        Args:
            question: User's question
            topic: Optional topic category for better context
            use_rag: Whether to use RAG for project-specific knowledge
            temperature: Override default temperature
            max_tokens: Override default max tokens
            
        Returns:
            Structured LearningResponse
        """
        if not self.client:
            if self._own_client:
                self.client = create_client()
            else:
                raise ValueError("No SarvamClient available. Provide client or set SARVAM_API_KEY.")
        
        rag_context = None
        rag_context_used = False
        
        if use_rag and self.rag_client:
            rag_context = await self._retrieve_rag_context(question, topic)
            rag_context_used = rag_context is not None
        
        system_instruction = self._get_system_instruction(topic)
        user_prompt = self._build_user_prompt(question, topic, rag_context)
        
        try:
            llm_response = await self.client.chat(
                user_message=user_prompt,
                system_instruction=system_instruction,
                conversation_history=self._conversation_history[-6:] if self._conversation_history else None,
                temperature=temperature or self.default_temperature,
                max_tokens=max_tokens or self.default_max_tokens,
            )
        except SarvamAuthenticationError:
            raise LearningAssistantError("Authentication failed. Check SARVAM_API_KEY.")
        except SarvamRateLimitError:
            raise LearningAssistantError("Rate limit exceeded. Please try again later.")
        except SarvamTimeoutError:
            raise LearningAssistantError("Request timed out. Please try again.")
        except SarvamAPIError as e:
            raise LearningAssistantError(f"API error: {e}")
        except SarvamError as e:
            raise LearningAssistantError(f"LLM error: {e}")
        
        self._conversation_history.append(Message(role="user", content=question))
        self._conversation_history.append(Message(role="assistant", content=llm_response))
        
        if len(self._conversation_history) > 20:
            self._conversation_history = self._conversation_history[-20:]
        
        return self._parse_response(llm_response, topic, rag_context_used)

    async def explain_concept(
        self,
        concept: str,
        topic: Optional[Topic] = None,
        use_rag: bool = True,
    ) -> LearningResponse:
        """
        Get a simple explanation of a business concept.
        
        Args:
            concept: Concept to explain (e.g., "working capital", "break-even")
            topic: Optional topic category
            use_rag: Whether to use RAG
            
        Returns:
            Structured LearningResponse with definition focus
        """
        question = f"Explain '{concept}' simply with practical examples for a woman entrepreneur in India."
        response = await self.ask(question, topic, use_rag)
        response.response_type = ResponseType.DEFINITION
        return response

    async def get_step_by_step_guide(
        self,
        task: str,
        topic: Optional[Topic] = None,
        use_rag: bool = True,
    ) -> LearningResponse:
        """
        Get a step-by-step guide for a business task.
        
        Args:
            task: Task to guide (e.g., "register SHG as cooperative", "price my products")
            topic: Optional topic category
            use_rag: Whether to use RAG
            
        Returns:
            Structured LearningResponse with step-by-step focus
        """
        question = f"Give me a step-by-step guide for: {task}. Keep it practical for Indian context."
        response = await self.ask(question, topic, use_rag)
        response.response_type = ResponseType.STEP_BY_STEP
        return response

    async def compare_options(
        self,
        option_a: str,
        option_b: str,
        context: str,
        topic: Optional[Topic] = None,
        use_rag: bool = True,
    ) -> LearningResponse:
        """
        Compare two business options with pros/cons.
        
        Args:
            option_a: First option
            option_b: Second option
            context: Business context for comparison
            topic: Optional topic category
            use_rag: Whether to use RAG
            
        Returns:
            Structured LearningResponse with comparison
        """
        question = f"Compare these two options for {context}: Option A: {option_a} vs Option B: {option_b}. Give pros, cons, and recommendation."
        response = await self.ask(question, topic, use_rag)
        response.response_type = ResponseType.RECOMMENDATION
        return response

    def clear_history(self):
        """Clear conversation history."""
        self._conversation_history.clear()

    def get_history(self) -> List[Message]:
        """Get conversation history."""
        return self._conversation_history.copy()


class LearningAssistantError(Exception):
    """Exception for Learning Assistant errors."""
    pass


async def create_learning_assistant(
    rag_client: Optional[Any] = None,
    **kwargs
) -> LearningAssistant:
    """
    Factory function to create a LearningAssistant with SarvamClient.
    
    Args:
        rag_client: Optional RAG client for knowledge retrieval
        **kwargs: Additional arguments for LearningAssistant
        
    Returns:
        Configured LearningAssistant instance
    """
    client = create_client()
    assistant = LearningAssistant(client=client, rag_client=rag_client, **kwargs)
    return assistant


def sync_ask(
    question: str,
    topic: Optional[Topic] = None,
    use_rag: bool = False,
    **kwargs
) -> LearningResponse:
    """
    Synchronous wrapper for simple use cases.
    
    Note: Creates new client each call. For multiple calls, use async version.
    RAG is disabled by default in sync mode (requires async RAG client).
    
    Example:
        response = sync_ask("What is profit margin?", topic=Topic.PROFIT)
        print(response.to_user_friendly())
    """
    import asyncio
    
    async def _run():
        async with create_learning_assistant(rag_client=None if not use_rag else kwargs.get("rag_client")) as assistant:
            return await assistant.ask(question, topic, use_rag=use_rag)
    
    return asyncio.run(_run())


if __name__ == "__main__":
    import sys
    
    async def demo():
        print("=== Learning Assistant Demo ===\n")
        
        if not os.getenv("SARVAM_API_KEY"):
            print("ERROR: SARVAM_API_KEY not set.")
            print("Set it: export SARVAM_API_KEY='your-key'")
            return
        
        async with create_learning_assistant() as assistant:
            print("--- Concept Explanation ---")
            response = await assistant.explain_concept("working capital", Topic.FINANCIAL_LITERACY)
            print(response.to_user_friendly())
            print()
            
            print("--- Step-by-Step Guide ---")
            response = await assistant.get_step_by_step_guide("price my handmade pickles", Topic.PRICING)
            print(response.to_user_friendly())
            print()
            
            print("--- General Question ---")
            response = await assistant.ask("How do I manage cash flow in my tailoring business?", Topic.CASH_FLOW)
            print(response.to_user_friendly())
    
    asyncio.run(demo())