"""
Text extraction from raw OCR output.

Converts structured OCR results (InvoiceOCRResult) into clean, normalized text
suitable for downstream field extraction. No business logic or field extraction.
"""

import logging
import re
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from .invoice_ocr import InvoiceOCRResult, OCRPage, OCRLine, OCRWord, BoundingBox

logger = logging.getLogger(__name__)


class TextExtractionError(Exception):
    """Base exception for text extraction errors."""
    pass


class MalformedOCRResultError(TextExtractionError):
    """Raised when OCR result structure is invalid."""
    pass


@dataclass
class ExtractedText:
    """Clean text output from OCR result."""
    full_text: str
    pages: List[str]
    lines: List[str]
    word_count: int
    line_count: int
    page_count: int
    avg_confidence: float
    low_confidence_regions: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "full_text": self.full_text,
            "pages": self.pages,
            "lines": self.lines,
            "word_count": self.word_count,
            "line_count": self.line_count,
            "page_count": self.page_count,
            "avg_confidence": self.avg_confidence,
            "low_confidence_regions": self.low_confidence_regions,
        }


class TextExtractor:
    """
    Extract clean text from OCR results.

    Operations:
    - Join words into lines preserving reading order
    - Join lines into pages with appropriate spacing
    - Filter noise (very low confidence, single chars, artifacts)
    - Normalize whitespace
    - Track confidence metrics
    - Identify low-confidence regions for review
    """

    MIN_WORD_CONFIDENCE = 0.3
    MIN_LINE_CONFIDENCE = 0.4
    MIN_WORD_LENGTH = 1
    NOISE_PATTERNS = [
        r"^[^\w\s]{1,2}$",  # Single punctuation
        r"^[\|\\\/]{1,3}$",  # Line drawing artifacts
        r"^[\.\,\;\:\!\?]{2,}$",  # Repeated punctuation
    ]

    def __init__(
        self,
        min_word_confidence: float = MIN_WORD_CONFIDENCE,
        min_line_confidence: float = MIN_LINE_CONFIDENCE,
        min_word_length: int = MIN_WORD_LENGTH,
        preserve_layout: bool = True,
        join_hyphenated: bool = True,
    ):
        """
        Initialize text extractor.

        Args:
            min_word_confidence: Minimum word confidence to include (0-1).
            min_line_confidence: Minimum line confidence to include (0-1).
            min_word_length: Minimum word length to include.
            preserve_layout: Whether to preserve page/line structure.
            join_hyphenated: Join words split across lines with hyphen.
        """
        self.min_word_confidence = min_word_confidence
        self.min_line_confidence = min_line_confidence
        self.min_word_length = min_word_length
        self.preserve_layout = preserve_layout
        self.join_hyphenated = join_hyphenated
        self._noise_regex = [re.compile(p) for p in self.NOISE_PATTERNS]

    def extract(self, ocr_result: InvoiceOCRResult) -> ExtractedText:
        """
        Extract clean text from OCR result.

        Args:
            ocr_result: Normalized OCR result from InvoiceOCRClient.

        Returns:
            ExtractedText with cleaned text and metadata.

        Raises:
            MalformedOCRResultError: If OCR result structure is invalid.
        """
        if not ocr_result or not ocr_result.pages:
            raise MalformedOCRResultError("OCR result has no pages")

        all_pages_text = []
        all_lines = []
        all_words = []
        low_confidence_regions = []
        total_confidence = 0.0
        confidence_count = 0

        for page in ocr_result.pages:
            page_text, page_lines, page_words, page_low_conf = self._process_page(page)
            all_pages_text.append(page_text)
            all_lines.extend(page_lines)
            all_words.extend(page_words)
            low_confidence_regions.extend(page_low_conf)

            for word in page_words:
                total_confidence += word.get("confidence", 0)
                confidence_count += 1

        avg_confidence = total_confidence / confidence_count if confidence_count > 0 else 0.0

        full_text = "\n\n".join(all_pages_text) if self.preserve_layout else " ".join(all_pages_text)

        return ExtractedText(
            full_text=full_text,
            pages=all_pages_text,
            lines=all_lines,
            word_count=len(all_words),
            line_count=len(all_lines),
            page_count=len(ocr_result.pages),
            avg_confidence=avg_confidence,
            low_confidence_regions=low_confidence_regions,
        )

    def _process_page(self, page: OCRPage) -> tuple[str, List[str], List[Dict], List[Dict]]:
        """Process a single page into clean text."""
        if not page.lines:
            return "", [], [], []

        lines_text = []
        all_words = []
        low_conf_regions = []
        line_buffer = []

        for line in page.lines:
            line_text, words, line_low_conf = self._process_line(line, page.page_number)
            if line_text:
                lines_text.append(line_text)
                line_buffer.append(line_text)
            all_words.extend(words)
            low_conf_regions.extend(line_low_conf)

        page_text = "\n".join(lines_text) if lines_text else ""

        return page_text, line_buffer, all_words, low_conf_regions

    def _process_line(self, line: OCRLine, page_num: int) -> tuple[str, List[Dict], List[Dict]]:
        """Process a single line into clean text."""
        if not line.words:
            return "", [], []

        if line.confidence < self.min_line_confidence:
            return "", [], [{
                "page": page_num,
                "bbox": line.bbox.to_dict() if line.bbox else {},
                "text": line.text[:50],
                "confidence": line.confidence,
                "reason": "line_confidence_below_threshold",
            }]

        words_text = []
        words_data = []
        low_conf_words = []

        for word in line.words:
            word_text, word_data, is_low = self._process_word(word, page_num, line)
            if word_text:
                words_text.append(word_text)
            if word_data:
                words_data.append(word_data)
            if is_low:
                low_conf_words.append(is_low)

        if not words_text:
            return "", [], low_conf_words

        line_text = " ".join(words_text)
        line_text = self._clean_line(line_text)

        if self.join_hyphenated and line_text.endswith("-"):
            line_text = line_text[:-1] + " "

        return line_text, words_data, low_conf_words

    def _process_word(self, word: OCRWord, page_num: int, line: OCRLine) -> tuple[str, Optional[Dict], Optional[Dict]]:
        """Process a single word."""
        text = word.text.strip() if word.text else ""
        confidence = word.confidence if word.confidence else 0.0

        if not text:
            return "", None, None

        if len(text) < self.min_word_length:
            return "", None, None

        if confidence < self.min_word_confidence:
            return "", None, {
                "page": page_num,
                "bbox": word.bbox.to_dict() if word.bbox else {},
                "text": text,
                "confidence": confidence,
                "reason": "word_confidence_below_threshold",
            }

        if any(rx.match(text) for rx in self._noise_regex):
            return "", None, {
                "page": page_num,
                "bbox": word.bbox.to_dict() if word.bbox else {},
                "text": text,
                "confidence": confidence,
                "reason": "noise_pattern",
            }

        word_data = {
            "text": text,
            "confidence": confidence,
            "bbox": word.bbox.to_dict() if word.bbox else {},
            "page": page_num,
        }

        return text, word_data, None

    def _clean_line(self, line: str) -> str:
        """Clean a line of text."""
        line = re.sub(r"\s+", " ", line)
        line = line.strip()
        line = re.sub(r"[ \t]{2,}", " ", line)
        return line

    def extract_simple(self, ocr_result: InvoiceOCRResult) -> str:
        """
        Simple extraction returning only full text.

        Args:
            ocr_result: Normalized OCR result.

        Returns:
            Clean full text string.
        """
        extracted = self.extract(ocr_result)
        return extracted.full_text


def extract_text(ocr_result: InvoiceOCRResult, **kwargs) -> ExtractedText:
    """
    Convenience function to extract text from OCR result.

    Args:
        ocr_result: Normalized OCR result from InvoiceOCRClient.
        **kwargs: Passed to TextExtractor constructor.

    Returns:
        ExtractedText with cleaned text and metadata.
    """
    extractor = TextExtractor(**kwargs)
    return extractor.extract(ocr_result)


def extract_text_simple(ocr_result: InvoiceOCRResult, **kwargs) -> str:
    """
    Convenience function to extract simple full text.

    Args:
        ocr_result: Normalized OCR result.
        **kwargs: Passed to TextExtractor constructor.

    Returns:
        Clean full text string.
    """
    extractor = TextExtractor(**kwargs)
    return extractor.extract_simple(ocr_result)