"""
Invoice validation.

Validates extracted invoice fields for completeness, consistency, and correctness.
Returns structured result with errors, warnings, and normalized data.
"""

import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
from decimal import Decimal, InvalidOperation

from .field_extraction import ExtractedInvoice, ExtractedField, InvoiceItem, Party, ExtractionStatus

logger = logging.getLogger(__name__)


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """A single validation issue."""
    severity: ValidationSeverity
    code: str
    message: str
    field_path: str
    expected: Any = None
    actual: Any = None
    suggestion: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity.value,
            "code": self.code,
            "message": self.message,
            "field_path": self.field_path,
            "expected": self.expected,
            "actual": self.actual,
            "suggestion": self.suggestion,
        }


@dataclass
class ValidationResult:
    """Complete validation result."""
    valid: bool
    errors: List[ValidationIssue]
    warnings: List[ValidationIssue]
    info: List[ValidationIssue]
    normalized_data: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": [w.to_dict() for w in self.warnings],
            "info": [i.to_dict() for i in self.info],
            "normalized_data": self.normalized_data,
        }

    def add_error(self, code: str, message: str, field_path: str, expected: Any = None, actual: Any = None, suggestion: Optional[str] = None):
        self.errors.append(ValidationIssue(ValidationSeverity.ERROR, code, message, field_path, expected, actual, suggestion))
        self.valid = False

    def add_warning(self, code: str, message: str, field_path: str, expected: Any = None, actual: Any = None, suggestion: Optional[str] = None):
        self.warnings.append(ValidationIssue(ValidationSeverity.WARNING, code, message, field_path, expected, actual, suggestion))

    def add_info(self, code: str, message: str, field_path: str, expected: Any = None, actual: Any = None, suggestion: Optional[str] = None):
        self.info.append(ValidationIssue(ValidationSeverity.INFO, code, message, field_path, expected, actual, suggestion))


class InvoiceValidator:
    """
    Validate extracted invoice data.

    Checks:
    - Required fields present
    - Data type correctness
    - Arithmetic consistency (qty * unit_price = total, subtotal + tax = total)
    - Value ranges and sanity checks
    - GSTIN/PAN format validation
    - Date format validation
    """

    REQUIRED_FIELDS = [
        "invoice_number",
        "invoice_date",
        "supplier.name",
        "buyer.name",
        "total_amount",
    ]

    REQUIRED_ITEM_FIELDS = ["description"]

    MAX_ITEMS = 100
    MAX_DESCRIPTION_LENGTH = 500
    MAX_AMOUNT = 10_000_000_000
    MAX_QUANTITY = 1_000_000
    MAX_UNIT_PRICE = 10_000_000

    GSTIN_REGEX = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
    PAN_REGEX = r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$"

    def __init__(
        self,
        tolerance: float = 0.02,
        require_gstin: bool = True,
        require_items: bool = True,
        strict_dates: bool = True,
    ):
        """
        Initialize validator.

        Args:
            tolerance: Relative tolerance for arithmetic checks (default 2%).
            require_gstin: Whether GSTIN is required for Indian invoices.
            require_items: Whether at least one line item is required.
            strict_dates: Whether to enforce strict date validation.
        """
        self.tolerance = tolerance
        self.require_gstin = require_gstin
        self.require_items = require_items
        self.strict_dates = strict_dates

    def validate(self, invoice: ExtractedInvoice) -> ValidationResult:
        """
        Validate complete extracted invoice.

        Args:
            invoice: ExtractedInvoice from field_extraction.py

        Returns:
            ValidationResult with errors, warnings, and normalized data.
        """
        result = ValidationResult(
            valid=True,
            errors=[],
            warnings=[],
            info=[],
            normalized_data={},
        )

        self._validate_required_fields(invoice, result)
        self._validate_data_types(invoice, result)
        self._validate_supplier_buyer(invoice, result)
        self._validate_items(invoice, result)
        self._validate_amounts(invoice, result)
        self._validate_arithmetic(invoice, result)
        self._validate_dates(invoice, result)
        self._validate_gstin_pan(invoice, result)
        self._build_normalized_data(invoice, result)

        return result

    def _validate_required_fields(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Check required fields are present and extracted."""
        field_map = {
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date,
            "supplier.name": invoice.supplier,
            "buyer.name": invoice.buyer,
            "total_amount": invoice.total_amount,
        }

        for field_name, field_obj in field_map.items():
            if field_name in ("supplier.name", "buyer.name"):
                actual_value = field_obj.name if isinstance(field_obj, Party) else None
                status = field_obj.status if isinstance(field_obj, Party) else ExtractionStatus.NOT_FOUND
            else:
                actual_value = field_obj.value if isinstance(field_obj, ExtractedField) else None
                status = field_obj.status if isinstance(field_obj, ExtractedField) else ExtractionStatus.NOT_FOUND

            if status == ExtractionStatus.NOT_FOUND:
                result.add_error(
                    "REQUIRED_FIELD_MISSING",
                    f"Required field '{field_name}' not found in extraction",
                    field_name,
                    expected="extracted value",
                    actual="not_found",
                    suggestion="Check OCR quality or field extraction patterns",
                )
            elif status == ExtractionStatus.PARTIAL:
                result.add_warning(
                    "REQUIRED_FIELD_PARTIAL",
                    f"Required field '{field_name}' partially extracted",
                    field_name,
                    expected="complete value",
                    actual=str(actual_value)[:100],
                )
            elif status == ExtractionStatus.LOW_CONFIDENCE:
                result.add_warning(
                    "REQUIRED_FIELD_LOW_CONFIDENCE",
                    f"Required field '{field_name}' has low confidence",
                    field_name,
                    expected="high confidence",
                    actual=f"confidence={field_obj.confidence:.2f}",
                )

        if self.require_items and not invoice.items:
            result.add_error(
                "NO_ITEMS",
                "No line items found on invoice",
                "items",
                expected="at least 1 item",
                actual="0 items",
                suggestion="Check item extraction patterns or OCR quality",
            )

    def _validate_data_types(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate data types of extracted fields."""
        if invoice.invoice_number.value is not None:
            if not isinstance(invoice.invoice_number.value, str):
                result.add_error(
                    "INVALID_TYPE",
                    "invoice_number must be string",
                    "invoice_number",
                    expected="string",
                    actual=type(invoice.invoice_number.value).__name__,
                )

        if invoice.total_amount.value is not None:
            if not isinstance(invoice.total_amount.value, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    "total_amount must be numeric",
                    "total_amount",
                    expected="number",
                    actual=type(invoice.total_amount.value).__name__,
                )

        for i, item in enumerate(invoice.items):
            if item.quantity is not None and not isinstance(item.quantity, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    f"Item {i} quantity must be numeric",
                    f"items[{i}].quantity",
                    expected="number",
                    actual=type(item.quantity).__name__,
                )
            if item.unit_price is not None and not isinstance(item.unit_price, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    f"Item {i} unit_price must be numeric",
                    f"items[{i}].unit_price",
                    expected="number",
                    actual=type(item.unit_price).__name__,
                )
            if item.total_price is not None and not isinstance(item.total_price, (int, float)):
                result.add_error(
                    "INVALID_TYPE",
                    f"Item {i} total_price must be numeric",
                    f"items[{i}].total_price",
                    expected="number",
                    actual=type(item.total_price).__name__,
                )

    def _validate_supplier_buyer(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate supplier and buyer party information."""
        for party_name, party in [("supplier", invoice.supplier), ("buyer", invoice.buyer)]:
            if party.name:
                if len(party.name) > self.MAX_DESCRIPTION_LENGTH:
                    result.add_warning(
                        "NAME_TOO_LONG",
                        f"{party_name} name exceeds maximum length",
                        f"{party_name}.name",
                        expected=f"<={self.MAX_DESCRIPTION_LENGTH} chars",
                        actual=f"{len(party.name)} chars",
                    )

            if party.gstin and not self._validate_gstin(party.gstin):
                result.add_warning(
                    "INVALID_GSTIN_FORMAT",
                    f"{party_name} GSTIN format invalid",
                    f"{party_name}.gstin",
                    expected="valid GSTIN format",
                    actual=party.gstin,
                    suggestion="Verify GSTIN: 2 digits + 5 letters + 4 digits + 1 letter + 1 digit + Z + 1 alphanumeric",
                )

            if party.pan and not self._validate_pan(party.pan):
                result.add_warning(
                    "INVALID_PAN_FORMAT",
                    f"{party_name} PAN format invalid",
                    f"{party_name}.pan",
                    expected="valid PAN format (5 letters + 4 digits + 1 letter)",
                    actual=party.pan,
                )

    def _validate_items(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate line items."""
        if len(invoice.items) > self.MAX_ITEMS:
            result.add_warning(
                "TOO_MANY_ITEMS",
                f"Invoice has {len(invoice.items)} items (max {self.MAX_ITEMS})",
                "items",
                expected=f"<={self.MAX_ITEMS}",
                actual=len(invoice.items),
            )

        for i, item in enumerate(invoice.items):
            path = f"items[{i}]"

            if not item.description or len(item.description.strip()) < 2:
                result.add_error(
                    "MISSING_DESCRIPTION",
                    f"Item {i} missing or too short description",
                    f"{path}.description",
                    expected="non-empty string",
                    actual=item.description or "empty",
                )

            if item.description and len(item.description) > self.MAX_DESCRIPTION_LENGTH:
                result.add_warning(
                    "DESCRIPTION_TOO_LONG",
                    f"Item {i} description exceeds maximum length",
                    f"{path}.description",
                    expected=f"<={self.MAX_DESCRIPTION_LENGTH} chars",
                    actual=f"{len(item.description)} chars",
                )

            if item.quantity is not None:
                if item.quantity <= 0:
                    result.add_error(
                        "INVALID_QUANTITY",
                        f"Item {i} quantity must be positive",
                        f"{path}.quantity",
                        expected="> 0",
                        actual=item.quantity,
                    )
                elif item.quantity > self.MAX_QUANTITY:
                    result.add_warning(
                        "QUANTITY_UNUSUALLY_HIGH",
                        f"Item {i} quantity unusually high",
                        f"{path}.quantity",
                        expected=f"<={self.MAX_QUANTITY}",
                        actual=item.quantity,
                    )

            if item.unit_price is not None:
                if item.unit_price < 0:
                    result.add_error(
                        "NEGATIVE_UNIT_PRICE",
                        f"Item {i} unit_price cannot be negative",
                        f"{path}.unit_price",
                        expected=">= 0",
                        actual=item.unit_price,
                    )
                elif item.unit_price > self.MAX_UNIT_PRICE:
                    result.add_warning(
                        "UNIT_PRICE_UNUSUALLY_HIGH",
                        f"Item {i} unit_price unusually high",
                        f"{path}.unit_price",
                        expected=f"<={self.MAX_UNIT_PRICE}",
                        actual=item.unit_price,
                    )

            if item.total_price is not None:
                if item.total_price < 0:
                    result.add_error(
                        "NEGATIVE_TOTAL_PRICE",
                        f"Item {i} total_price cannot be negative",
                        f"{path}.total_price",
                        expected=">= 0",
                        actual=item.total_price,
                    )

    def _validate_amounts(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate monetary amounts."""
        for field_name, field_obj in [
            ("subtotal", invoice.subtotal),
            ("tax_total", invoice.tax_total),
            ("total_amount", invoice.total_amount),
        ]:
            if field_obj.value is not None:
                if not isinstance(field_obj.value, (int, float)):
                    continue
                if field_obj.value < 0:
                    result.add_error(
                        "NEGATIVE_AMOUNT",
                        f"{field_name} cannot be negative",
                        field_name,
                        expected=">= 0",
                        actual=field_obj.value,
                    )
                elif field_obj.value > self.MAX_AMOUNT:
                    result.add_warning(
                        "AMOUNT_UNUSUALLY_HIGH",
                        f"{field_name} unusually high",
                        field_name,
                        expected=f"<={self.MAX_AMOUNT}",
                        actual=field_obj.value,
                    )

    def _validate_arithmetic(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate arithmetic consistency."""
        if invoice.subtotal.value is not None and invoice.tax_total.value is not None and invoice.total_amount.value is not None:
            expected_total = invoice.subtotal.value + invoice.tax_total.value
            actual_total = invoice.total_amount.value
            if not self._approx_equal(expected_total, actual_total):
                diff = abs(expected_total - actual_total)
                result.add_error(
                    "ARITHMETIC_MISMATCH",
                    f"subtotal + tax_total ({expected_total:.2f}) != total_amount ({actual_total:.2f})",
                    "total_amount",
                    expected=round(expected_total, 2),
                    actual=actual_total,
                    suggestion=f"Difference: {diff:.2f}. Check tax calculation or missing charges.",
                )

        if invoice.items:
            items_subtotal = sum(item.total_price for item in invoice.items if item.total_price is not None)
            if items_subtotal > 0 and invoice.subtotal.value is not None:
                if not self._approx_equal(items_subtotal, invoice.subtotal.value):
                    result.add_warning(
                        "ITEMS_SUBTOTAL_MISMATCH",
                        f"Sum of item totals ({items_subtotal:.2f}) != invoice subtotal ({invoice.subtotal.value:.2f})",
                        "subtotal",
                        expected=round(items_subtotal, 2),
                        actual=invoice.subtotal.value,
                    )

            for i, item in enumerate(invoice.items):
                if item.quantity is not None and item.unit_price is not None and item.total_price is not None:
                    expected = item.quantity * item.unit_price
                    if not self._approx_equal(expected, item.total_price):
                        result.add_warning(
                            "ITEM_ARITHMETIC_MISMATCH",
                            f"Item {i} qty * unit_price ({expected:.2f}) != total_price ({item.total_price:.2f})",
                            f"items[{i}].total_price",
                            expected=round(expected, 2),
                            actual=item.total_price,
                        )

    def _validate_dates(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate date fields."""
        from datetime import datetime, date

        for field_name, field_obj in [
            ("invoice_date", invoice.invoice_date),
            ("due_date", invoice.due_date),
        ]:
            if field_obj.value:
                try:
                    parsed = datetime.strptime(field_obj.value, "%Y-%m-%d").date()
                    if self.strict_dates:
                        if parsed > date.today():
                            result.add_warning(
                                "FUTURE_DATE",
                                f"{field_name} is in the future",
                                field_name,
                                expected="<= today",
                                actual=field_obj.value,
                            )
                        if parsed < date(2000, 1, 1):
                            result.add_warning(
                                "DATE_TOO_OLD",
                                f"{field_name} is very old",
                                field_name,
                                expected=">= 2000-01-01",
                                actual=field_obj.value,
                            )
                except ValueError:
                    result.add_error(
                        "INVALID_DATE_FORMAT",
                        f"{field_name} has invalid format (expected YYYY-MM-DD)",
                        field_name,
                        expected="YYYY-MM-DD",
                        actual=field_obj.value,
                    )

        if invoice.invoice_date.value and invoice.due_date.value:
            try:
                inv_date = datetime.strptime(invoice.invoice_date.value, "%Y-%m-%d").date()
                due_date = datetime.strptime(invoice.due_date.value, "%Y-%m-%d").date()
                if due_date < inv_date:
                    result.add_warning(
                        "DUE_BEFORE_INVOICE",
                        "due_date is before invoice_date",
                        "due_date",
                        expected=">= invoice_date",
                        actual=invoice.due_date.value,
                    )
            except ValueError:
                pass

    def _validate_gstin_pan(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Validate GSTIN and PAN formats."""
        if self.require_gstin:
            if not invoice.supplier.gstin:
                result.add_warning(
                    "MISSING_SUPPLIER_GSTIN",
                    "Supplier GSTIN not found (required for Indian invoices)",
                    "supplier.gstin",
                    expected="valid GSTIN",
                    actual="not_found",
                )
            if not invoice.buyer.gstin:
                result.add_warning(
                    "MISSING_BUYER_GSTIN",
                    "Buyer GSTIN not found (required for Indian invoices)",
                    "buyer.gstin",
                    expected="valid GSTIN",
                    actual="not_found",
                )

    def _build_normalized_data(self, invoice: ExtractedInvoice, result: ValidationResult):
        """Build normalized output data preserving original values."""
        result.normalized_data = {
            "invoice_number": invoice.invoice_number.value,
            "invoice_date": invoice.invoice_date.value,
            "due_date": invoice.due_date.value,
            "supplier": {
                "name": invoice.supplier.name,
                "address": invoice.supplier.address,
                "gstin": invoice.supplier.gstin,
                "pan": invoice.supplier.pan,
            },
            "buyer": {
                "name": invoice.buyer.name,
                "address": invoice.buyer.address,
                "gstin": invoice.buyer.gstin,
                "pan": invoice.buyer.pan,
            },
            "items": [
                {
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit": item.unit,
                    "unit_price": item.unit_price,
                    "total_price": item.total_price,
                    "tax_rate": item.tax_rate,
                    "tax_amount": item.tax_amount,
                    "hsnsac": item.hsnsac,
                }
                for item in invoice.items
            ],
            "subtotal": invoice.subtotal.value,
            "tax_total": invoice.tax_total.value,
            "total_amount": invoice.total_amount.value,
            "currency": invoice.currency.value,
            "payment_terms": invoice.payment_terms.value,
            "notes": invoice.notes.value,
        }

    def _validate_gstin(self, gstin: str) -> bool:
        """Validate GSTIN format."""
        import re
        return bool(re.match(self.GSTIN_REGEX, gstin))

    def _validate_pan(self, pan: str) -> bool:
        """Validate PAN format."""
        import re
        return bool(re.match(self.PAN_REGEX, pan))

    def _approx_equal(self, a: float, b: float) -> bool:
        """Check if two floats are approximately equal within tolerance."""
        if a == b:
            return True
        if a == 0:
            return abs(b) < 0.01
        return abs(a - b) / abs(a) <= self.tolerance


def validate_invoice(invoice: ExtractedInvoice, **kwargs) -> ValidationResult:
    """
    Convenience function to validate an extracted invoice.

    Args:
        invoice: ExtractedInvoice from field_extraction.py
        **kwargs: Passed to InvoiceValidator constructor.

    Returns:
        ValidationResult with validation outcome.
    """
    validator = InvoiceValidator(**kwargs)
    return validator.validate(invoice)


def validate_invoice_dict(data: Dict[str, Any], **kwargs) -> ValidationResult:
    """
    Validate invoice from dictionary (e.g., JSON input).

    Args:
        data: Dictionary with invoice fields.
        **kwargs: Passed to InvoiceValidator constructor.

    Returns:
        ValidationResult with validation outcome.
    """
    from .field_extraction import ExtractedInvoice, ExtractedField, InvoiceItem, Party, ExtractionStatus

    def to_field(d: Dict, key: str, default=None) -> ExtractedField:
        v = d.get(key, default)
        if isinstance(v, dict):
            return ExtractedField(
                value=v.get("value"),
                status=ExtractionStatus(v.get("status", "not_found")),
                confidence=v.get("confidence", 0.0),
                source=v.get("source", "dict"),
            )
        return ExtractedField(value=v, status=ExtractionStatus.EXTRACTED if v is not None else ExtractionStatus.NOT_FOUND, confidence=1.0, source="dict")

    def to_party(d: Dict) -> Party:
        return Party(
            name=d.get("name"),
            address=d.get("address"),
            gstin=d.get("gstin"),
            pan=d.get("pan"),
            status=ExtractionStatus.EXTRACTED if d.get("name") else ExtractionStatus.NOT_FOUND,
        )

    def to_item(d: Dict) -> InvoiceItem:
        return InvoiceItem(
            description=d.get("description", ""),
            quantity=d.get("quantity"),
            unit=d.get("unit"),
            unit_price=d.get("unit_price"),
            total_price=d.get("total_price"),
            tax_rate=d.get("tax_rate"),
            tax_amount=d.get("tax_amount"),
            hsnsac=d.get("hsnsac"),
        )

    invoice = ExtractedInvoice(
        invoice_number=to_field(data, "invoice_number"),
        invoice_date=to_field(data, "invoice_date"),
        due_date=to_field(data, "due_date"),
        supplier=to_party(data.get("supplier", {})),
        buyer=to_party(data.get("buyer", {})),
        items=[to_item(i) for i in data.get("items", [])],
        subtotal=to_field(data, "subtotal"),
        tax_total=to_field(data, "tax_total"),
        total_amount=to_field(data, "total_amount"),
        currency=to_field(data, "currency", "INR"),
        payment_terms=to_field(data, "payment_terms"),
        notes=to_field(data, "notes"),
        raw_text=data.get("raw_text", ""),
        extraction_metadata=data.get("extraction_metadata", {}),
    )

    return validate_invoice(invoice, **kwargs)