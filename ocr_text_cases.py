"""
OCR Evaluation Test Cases for Invoice Validation.

Synthetic/mock invoice data for testing OCR extraction and validation.
No real sensitive invoices. No production API calls.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class ValidationResult(str, Enum):
    """Expected validation outcome."""
    VALID = "valid"
    INVALID_ERRORS = "invalid_errors"
    VALID_WITH_WARNINGS = "valid_with_warnings"


@dataclass
class OCRTestInput:
    """Input for OCR test case."""
    raw_ocr_text: str
    extracted_fields: Dict[str, Any]
    calculated_values: Optional[Dict[str, float]] = None


@dataclass
class ExpectedIssue:
    """Expected validation issue."""
    field: str
    issue_contains: str
    severity: str  # "error" or "warning"


@dataclass
class OCRTestCase:
    """Single OCR evaluation test case."""
    id: str
    name: str
    description: str
    input: OCRTestInput
    expected_validation_result: ValidationResult
    expected_errors: List[ExpectedIssue] = field(default_factory=list)
    expected_warnings: List[ExpectedIssue] = field(default_factory=list)
    expected_normalized_fields: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


def make_clear_invoice() -> OCRTestCase:
    """Test 1: Clear, complete invoice."""
    return OCRTestCase(
        id="ocr_001",
        name="Clear Invoice",
        description="Complete, well-formatted invoice with all fields and correct arithmetic",
        input=OCRTestInput(
            raw_ocr_text="""INVOICE
Invoice No: INV-2024-001
Date: 15/01/2024
Due Date: 14/02/2024

Vendor: ABC Traders
GSTIN: 27ABCDE1234F1Z5
Address: 123 Market St, Mumbai, Maharashtra

Buyer: XYZ Retail
GSTIN: 27FGHIJ5678K2Z6
Address: 456 Shop Rd, Pune, Maharashtra

Items:
1. Cotton Fabric - 10 mtr @ Rs 250/mtr = Rs 2,500.00
2. Silk Thread - 5 kg @ Rs 800/kg = Rs 4,000.00

Subtotal: Rs 6,500.00
CGST (9%): Rs 585.00
SGST (9%): Rs 585.00
Total: Rs 7,670.00""",
            extracted_fields={
                "invoice_number": "INV-2024-001",
                "invoice_date": "15/01/2024",
                "due_date": "14/02/2024",
                "vendor": {"name": "ABC Traders", "gstin": "27ABCDE1234F1Z5", "address": "123 Market St, Mumbai, Maharashtra", "state": "Maharashtra"},
                "buyer": {"name": "XYZ Retail", "gstin": "27FGHIJ5678K2Z6", "address": "456 Shop Rd, Pune, Maharashtra", "state": "Maharashtra"},
                "items": [
                    {"description": "Cotton Fabric", "hsn_sac": "", "quantity": 10, "unit": "mtr", "rate": 250.0, "amount": 2500.0, "tax_rate": 18.0},
                    {"description": "Silk Thread", "hsn_sac": "", "quantity": 5, "unit": "kg", "rate": 800.0, "amount": 4000.0, "tax_rate": 18.0},
                ],
                "subtotal": 6500.0,
                "cgst_total": 585.0,
                "sgst_total": 585.0,
                "igst_total": 0.0,
                "total_tax": 1170.0,
                "total_amount": 7670.0,
            },
            calculated_values={"subtotal": 6500.0, "cgst": 585.0, "sgst": 585.0, "total": 7670.0},
        ),
        expected_validation_result=ValidationResult.VALID,
        expected_normalized_fields={
            "invoice_number": "INV-2024-001",
            "invoice_date": "2024-01-15",
            "total_amount": 7670.0,
        },
        metadata={"quality": "high", "arithmetic_correct": True, "all_fields_present": True},
    )


def make_poor_quality_invoice() -> OCRTestCase:
    """Test 2: Poor quality OCR with noise."""
    return OCRTestCase(
        id="ocr_002",
        name="Poor Quality Invoice",
        description="OCR text with noise, misread characters, but recoverable fields",
        input=OCRTestInput(
            raw_ocr_text="""INVO1CE
Inv0ice N0: 1NV-2024-002
Date: 15/01/2024

Vendor: ABC Tr@ders
GSTIN: 27ABCDE1234F1Z5
Buyer: XYZ Ret@il
GSTIN: 27FGHIJ5678K2Z6

Items:
1. Cotton Fabr1c - 10 mtr @ Rs 250/mtr = Rs 2,500.00
2. S1lk Thread - 5 kg @ Rs 800/kg = Rs 4,000.00

Subt0tal: Rs 6,500.00
CGST (9%): Rs 585.00
SGST (9%): Rs 585.00
T0tal: Rs 7,670.00""",
            extracted_fields={
                "invoice_number": "INV-2024-002",
                "invoice_date": "15/01/2024",
                "vendor": {"name": "ABC Traders", "gstin": "27ABCDE1234F1Z5", "state": "Maharashtra"},
                "buyer": {"name": "XYZ Retail", "gstin": "27FGHIJ5678K2Z6", "state": "Maharashtra"},
                "items": [
                    {"description": "Cotton Fabric", "quantity": 10, "unit": "mtr", "rate": 250.0, "amount": 2500.0, "tax_rate": 18.0},
                    {"description": "Silk Thread", "quantity": 5, "unit": "kg", "rate": 800.0, "amount": 4000.0, "tax_rate": 18.0},
                ],
                "subtotal": 6500.0,
                "cgst_total": 585.0,
                "sgst_total": 585.0,
                "total_amount": 7670.0,
            },
            calculated_values={"subtotal": 6500.0, "cgst": 585.0, "sgst": 585.0, "total": 7670.0},
        ),
        expected_validation_result=ValidationResult.VALID_WITH_WARNINGS,
        expected_warnings=[
            ExpectedIssue(field="raw_ocr_text", issue_contains="noise", severity="warning"),
            ExpectedIssue(field="vendor.name", issue_contains="OCR", severity="warning"),
        ],
        expected_normalized_fields={
            "invoice_number": "INV-2024-002",
            "invoice_date": "2024-01-15",
            "vendor": {"name": "ABC Traders"},
        },
        metadata={"quality": "low", "ocr_noise": True, "arithmetic_correct": True},
    )


def make_missing_invoice_number() -> OCRTestCase:
    """Test 3: Missing invoice number."""
    return OCRTestCase(
        id="ocr_003",
        name="Missing Invoice Number",
        description="Invoice number not extracted from OCR",
        input=OCRTestInput(
            raw_ocr_text="""INVOICE
Date: 20/01/2024

Vendor: PQR Suppliers
GSTIN: 29PQRST9876M3Z7
Buyer: LMN Stores
GSTIN: 29UVWXY3456N4Z8

Items:
1. Steel Rods - 20 pcs @ Rs 150/pc = Rs 3,000.00

Subtotal: Rs 3,000.00
IGST (18%): Rs 540.00
Total: Rs 3,540.00""",
            extracted_fields={
                "invoice_number": None,
                "invoice_date": "20/01/2024",
                "vendor": {"name": "PQR Suppliers", "gstin": "29PQRST9876M3Z7", "state": "Karnataka"},
                "buyer": {"name": "LMN Stores", "gstin": "29UVWXY3456N4Z8", "state": "Karnataka"},
                "items": [
                    {"description": "Steel Rods", "quantity": 20, "unit": "pcs", "rate": 150.0, "amount": 3000.0, "tax_rate": 18.0},
                ],
                "subtotal": 3000.0,
                "igst_total": 540.0,
                "total_amount": 3540.0,
            },
            calculated_values={"subtotal": 3000.0, "igst": 540.0, "total": 3540.0},
        ),
        expected_validation_result=ValidationResult.INVALID_ERRORS,
        expected_errors=[
            ExpectedIssue(field="invoice_number", issue_contains="missing", severity="error"),
        ],
        expected_normalized_fields={
            "invoice_number": None,
            "invoice_date": "2024-01-20",
        },
        metadata={"quality": "medium", "missing_required_field": "invoice_number"},
    )


def make_missing_date() -> OCRTestCase:
    """Test 4: Missing invoice date."""
    return OCRTestCase(
        id="ocr_004",
        name="Missing Date",
        description="Invoice date not extracted",
        input=OCRTestInput(
            raw_ocr_text="""INVOICE
Invoice No: INV-2024-003

Vendor: DEF Wholesale
GSTIN: 07DEFGH1111J1Z1
Buyer: GHI Mart
GSTIN: 07IJKLM2222K2Z2

Items:
1. Plastic Containers - 50 pcs @ Rs 40/pc = Rs 2,000.00

Subtotal: Rs 2,000.00
CGST (9%): Rs 180.00
SGST (9%): Rs 180.00
Total: Rs 2,360.00""",
            extracted_fields={
                "invoice_number": "INV-2024-003",
                "invoice_date": None,
                "vendor": {"name": "DEF Wholesale", "gstin": "07DEFGH1111J1Z1", "state": "Delhi"},
                "buyer": {"name": "GHI Mart", "gstin": "07IJKLM2222K2Z2", "state": "Delhi"},
                "items": [
                    {"description": "Plastic Containers", "quantity": 50, "unit": "pcs", "rate": 40.0, "amount": 2000.0, "tax_rate": 18.0},
                ],
                "subtotal": 2000.0,
                "cgst_total": 180.0,
                "sgst_total": 180.0,
                "total_amount": 2360.0,
            },
            calculated_values={"subtotal": 2000.0, "cgst": 180.0, "sgst": 180.0, "total": 2360.0},
        ),
        expected_validation_result=ValidationResult.INVALID_ERRORS,
        expected_errors=[
            ExpectedIssue(field="invoice_date", issue_contains="missing", severity="error"),
        ],
        expected_normalized_fields={
            "invoice_number": "INV-2024-003",
            "invoice_date": None,
        },
        metadata={"quality": "medium", "missing_required_field": "invoice_date"},
    )


def make_missing_total() -> OCRTestCase:
    """Test 5: Missing total amount."""
    return OCRTestCase(
        id="ocr_005",
        name="Missing Total",
        description="Total amount not extracted, but calculable from line items",
        input=OCRTestInput(
            raw_ocr_text="""INVOICE
Invoice No: INV-2024-004
Date: 25/01/2024

Vendor: JKL Distributors
GSTIN: 33JKLMN3333L3Z3
Buyer: MNO Enterprises
GSTIN: 33OPQRS4444M4Z4

Items:
1. Copper Wire - 100 mtr @ Rs 80/mtr = Rs 8,000.00
2. PVC Pipe - 10 pcs @ Rs 200/pc = Rs 2,000.00

Subtotal: Rs 10,000.00
CGST (9%): Rs 900.00
SGST (9%): Rs 900.00""",
            extracted_fields={
                "invoice_number": "INV-2024-004",
                "invoice_date": "25/01/2024",
                "vendor": {"name": "JKL Distributors", "gstin": "33JKLMN3333L3Z3", "state": "Tamil Nadu"},
                "buyer": {"name": "MNO Enterprises", "gstin": "33OPQRS4444M4Z4", "state": "Tamil Nadu"},
                "items": [
                    {"description": "Copper Wire", "quantity": 100, "unit": "mtr", "rate": 80.0, "amount": 8000.0, "tax_rate": 18.0},
                    {"description": "PVC Pipe", "quantity": 10, "unit": "pcs", "rate": 200.0, "amount": 2000.0, "tax_rate": 18.0},
                ],
                "subtotal": 10000.0,
                "cgst_total": 900.0,
                "sgst_total": 900.0,
                "total_amount": None,
            },
            calculated_values={"subtotal": 10000.0, "cgst": 900.0, "sgst": 900.0, "total": 11800.0},
        ),
        expected_validation_result=ValidationResult.INVALID_ERRORS,
        expected_errors=[
            ExpectedIssue(field="total_amount", issue_contains="missing", severity="error"),
        ],
        expected_normalized_fields={
            "invoice_number": "INV-2024-004",
            "invoice_date": "2024-01-25",
            "total_amount": 11800.0,
        },
        metadata={"quality": "medium", "missing_required_field": "total_amount", "calculable": True},
    )


def make_incorrect_arithmetic() -> OCRTestCase:
    """Test 6: Incorrect arithmetic in extracted data."""
    return OCRTestCase(
        id="ocr_006",
        name="Incorrect Arithmetic",
        description="Extracted total doesn't match calculated subtotal + tax",
        input=OCRTestInput(
            raw_ocr_text="""INVOICE
Invoice No: INV-2024-005
Date: 30/01/2024

Vendor: RST Traders
GSTIN: 19RSTUV5555N5Z5
Buyer: UVW Shop
GSTIN: 19WXYZA6666O6Z6

Items:
1. Wooden Planks - 15 pcs @ Rs 500/pc = Rs 7,500.00

Subtotal: Rs 7,500.00
CGST (9%): Rs 675.00
SGST (9%): Rs 675.00
Total: Rs 9,500.00""",
            extracted_fields={
                "invoice_number": "INV-2024-005",
                "invoice_date": "30/01/2024",
                "vendor": {"name": "RST Traders", "gstin": "19RSTUV5555N5Z5", "state": "West Bengal"},
                "buyer": {"name": "UVW Shop", "gstin": "19WXYZA6666O6Z6", "state": "West Bengal"},
                "items": [
                    {"description": "Wooden Planks", "quantity": 15, "unit": "pcs", "rate": 500.0, "amount": 7500.0, "tax_rate": 18.0},
                ],
                "subtotal": 7500.0,
                "cgst_total": 675.0,
                "sgst_total": 675.0,
                "total_amount": 9500.0,
            },
            calculated_values={"subtotal": 7500.0, "cgst": 675.0, "sgst": 675.0, "total": 8850.0},
        ),
        expected_validation_result=ValidationResult.INVALID_ERRORS,
        expected_errors=[
            ExpectedIssue(field="total_amount", issue_contains="9500", severity="error"),
            ExpectedIssue(field="total_amount", issue_contains="8850", severity="error"),
        ],
        expected_normalized_fields={
            "invoice_number": "INV-2024-005",
            "invoice_date": "2024-01-30",
            "total_amount": 8850.0,
        },
        metadata={"quality": "medium", "arithmetic_mismatch": True, "difference": 650.0},
    )


def make_multiple_items() -> OCRTestCase:
    """Test 7: Invoice with multiple line items."""
    return OCRTestCase(
        id="ocr_007",
        name="Multiple Items",
        description="Invoice with 5 line items, mixed tax rates",
        input=OCRTestInput(
            raw_ocr_text="""INVOICE
Invoice No: INV-2024-006
Date: 05/02/2024

Vendor: Mega Supplies
GSTIN: 24ABCDE7777P7Z7
Buyer: Small Mart
GSTIN: 24FGHIJ8888Q8Z8

Items:
1. Rice 25kg - 10 bags @ Rs 800/bag = Rs 8,000.00 (5% GST)
2. Wheat 20kg - 15 bags @ Rs 600/bag = Rs 9,000.00 (5% GST)
3. Sugar 1kg - 50 pcs @ Rs 45/pc = Rs 2,250.00 (5% GST)
4. Tea 250g - 20 boxes @ Rs 120/box = Rs 2,400.00 (12% GST)
5. Biscuits - 30 packs @ Rs 30/pack = Rs 900.00 (18% GST)

Subtotal: Rs 22,550.00
CGST: Rs 1,127.50
SGST: Rs 1,127.50
Total: Rs 24,805.00""",
            extracted_fields={
                "invoice_number": "INV-2024-006",
                "invoice_date": "05/02/2024",
                "vendor": {"name": "Mega Supplies", "gstin": "24ABCDE7777P7Z7", "state": "Gujarat"},
                "buyer": {"name": "Small Mart", "gstin": "24FGHIJ8888Q8Z8", "state": "Gujarat"},
                "items": [
                    {"description": "Rice 25kg", "hsn_sac": "1006", "quantity": 10, "unit": "bags", "rate": 800.0, "amount": 8000.0, "tax_rate": 5.0},
                    {"description": "Wheat 20kg", "hsn_sac": "1001", "quantity": 15, "unit": "bags", "rate": 600.0, "amount": 9000.0, "tax_rate": 5.0},
                    {"description": "Sugar 1kg", "hsn_sac": "1701", "quantity": 50, "unit": "pcs", "rate": 45.0, "amount": 2250.0, "tax_rate": 5.0},
                    {"description": "Tea 250g", "hsn_sac": "0902", "quantity": 20, "unit": "boxes", "rate": 120.0, "amount": 2400.0, "tax_rate": 12.0},
                    {"description": "Biscuits", "hsn_sac": "1905", "quantity": 30, "unit": "packs", "rate": 30.0, "amount": 900.0, "tax_rate": 18.0},
                ],
                "subtotal": 22550.0,
                "cgst_total": 1127.5,
                "sgst_total": 1127.5,
                "total_amount": 24805.0,
            },
            calculated_values={"subtotal": 22550.0, "cgst": 1127.5, "sgst": 1127.5, "total": 24805.0},
        ),
        expected_validation_result=ValidationResult.VALID,
        expected_normalized_fields={
            "invoice_number": "INV-2024-006",
            "invoice_date": "2024-02-05",
            "total_amount": 24805.0,
            "items_count": 5,
        },
        metadata={"quality": "high", "item_count": 5, "mixed_tax_rates": True, "arithmetic_correct": True},
    )


def make_tax_information() -> OCRTestCase:
    """Test 8: Detailed tax information with IGST."""
    return OCRTestCase(
        id="ocr_008",
        name="Tax Information - Interstate",
        description="Interstate invoice with IGST, HSN codes, place of supply",
        input=OCRTestInput(
            raw_ocr_text="""TAX INVOICE
Invoice No: INV-2024-007
Date: 10/02/2024
Place of Supply: Maharashtra (27)

Vendor: South India Textiles
GSTIN: 29ABCDE1111F1Z5
Address: Bangalore, Karnataka (29)

Buyer: Mumbai Fashion House
GSTIN: 27FGHIJ2222G2Z6
Address: Mumbai, Maharashtra (27)

Items:
1. Cotton Sarees (HSN 5208) - 20 pcs @ Rs 1,200/pc = Rs 24,000.00
2. Silk Sarees (HSN 5007) - 10 pcs @ Rs 3,500/pc = Rs 35,000.00

Taxable Value: Rs 59,000.00
IGST (5%): Rs 2,950.00
Total: Rs 61,950.00""",
            extracted_fields={
                "invoice_number": "INV-2024-007",
                "invoice_date": "10/02/2024",
                "place_of_supply": "Maharashtra",
                "vendor": {"name": "South India Textiles", "gstin": "29ABCDE1111F1Z5", "state": "Karnataka"},
                "buyer": {"name": "Mumbai Fashion House", "gstin": "27FGHIJ2222G2Z6", "state": "Maharashtra"},
                "items": [
                    {"description": "Cotton Sarees", "hsn_sac": "5208", "quantity": 20, "unit": "pcs", "rate": 1200.0, "amount": 24000.0, "tax_rate": 5.0},
                    {"description": "Silk Sarees", "hsn_sac": "5007", "quantity": 10, "unit": "pcs", "rate": 3500.0, "amount": 35000.0, "tax_rate": 5.0},
                ],
                "subtotal": 59000.0,
                "igst_total": 2950.0,
                "cgst_total": 0.0,
                "sgst_total": 0.0,
                "total_amount": 61950.0,
            },
            calculated_values={"subtotal": 59000.0, "igst": 2950.0, "total": 61950.0},
        ),
        expected_validation_result=ValidationResult.VALID,
        expected_normalized_fields={
            "invoice_number": "INV-2024-007",
            "invoice_date": "2024-02-10",
            "vendor_state": "Karnataka",
            "buyer_state": "Maharashtra",
            "tax_type": "IGST",
            "total_amount": 61950.0,
        },
        metadata={"quality": "high", "interstate": True, "tax_type": "IGST", "hsn_codes_present": True},
    )


def make_malformed_ocr() -> OCRTestCase:
    """Test 9: Malformed OCR response (garbled text)."""
    return OCRTestCase(
        id="ocr_009",
        name="Malformed OCR Response",
        description="OCR output is garbled, fields cannot be reliably extracted",
        input=OCRTestInput(
            raw_ocr_text="""XJ92KL INVOICE 8472
V3NDOR: ????
G5T1N: 27ABC
BUY3R: XYZ
D@TE: 15//2024
ITEMS: ????
T0T@L: ????""",
            extracted_fields={
                "invoice_number": None,
                "invoice_date": None,
                "vendor": {"name": None, "gstin": "27ABC", "state": None},
                "buyer": {"name": "XYZ", "gstin": None, "state": None},
                "items": [],
                "subtotal": None,
                "total_amount": None,
            },
            calculated_values=None,
        ),
        expected_validation_result=ValidationResult.INVALID_ERRORS,
        expected_errors=[
            ExpectedIssue(field="invoice_number", issue_contains="missing", severity="error"),
            ExpectedIssue(field="invoice_date", issue_contains="missing", severity="error"),
            ExpectedIssue(field="vendor.name", issue_contains="missing", severity="error"),
            ExpectedIssue(field="vendor.gstin", issue_contains="invalid", severity="error"),
            ExpectedIssue(field="items", issue_contains="missing", severity="error"),
            ExpectedIssue(field="total_amount", issue_contains="missing", severity="error"),
        ],
        expected_normalized_fields={},
        metadata={"quality": "very_low", "malformed": True, "recoverable": False},
    )


def make_sarvam_ocr_failure() -> OCRTestCase:
    """Test 10: Sarvam OCR service failure."""
    return OCRTestCase(
        id="ocr_010",
        name="Sarvam OCR Failure",
        description="OCR service returned error, no extraction performed",
        input=OCRTestInput(
            raw_ocr_text="OCR_SERVICE_ERROR: Timeout after 30s",
            extracted_fields={},
            calculated_values=None,
        ),
        expected_validation_result=ValidationResult.INVALID_ERRORS,
        expected_errors=[
            ExpectedIssue(field="ocr_service", issue_contains="timeout", severity="error"),
            ExpectedIssue(field="invoice_number", issue_contains="missing", severity="error"),
            ExpectedIssue(field="invoice_date", issue_contains="missing", severity="error"),
            ExpectedIssue(field="vendor", issue_contains="missing", severity="error"),
            ExpectedIssue(field="items", issue_contains="missing", severity="error"),
        ],
        expected_normalized_fields={},
        metadata={"quality": "none", "ocr_failure": True, "error_type": "timeout"},
    )


ALL_OCR_TEST_CASES = [
    make_clear_invoice(),
    make_poor_quality_invoice(),
    make_missing_invoice_number(),
    make_missing_date(),
    make_missing_total(),
    make_incorrect_arithmetic(),
    make_multiple_items(),
    make_tax_information(),
    make_malformed_ocr(),
    make_sarvam_ocr_failure(),
]


def get_ocr_test_cases(
    validation_result: Optional[ValidationResult] = None,
) -> List[OCRTestCase]:
    """Filter OCR test cases by expected validation result."""
    cases = ALL_OCR_TEST_CASES
    if validation_result:
        cases = [c for c in cases if c.expected_validation_result == validation_result]
    return cases


def get_ocr_test_case_by_id(test_id: str) -> Optional[OCRTestCase]:
    """Get a single OCR test case by ID."""
    for case in ALL_OCR_TEST_CASES:
        if case.id == test_id:
            return case
    return None


__all__ = [
    "ValidationResult",
    "OCRTestInput",
    "ExpectedIssue",
    "OCRTestCase",
    "ALL_OCR_TEST_CASES",
    "get_ocr_test_cases",
    "get_ocr_test_case_by_id",
]