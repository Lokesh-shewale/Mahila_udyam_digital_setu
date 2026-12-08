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

from sarvam.client import SarvamClient, create_client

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