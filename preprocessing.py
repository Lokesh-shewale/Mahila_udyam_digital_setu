"""
Invoice document preprocessing for OCR preparation.

This module prepares invoice documents (images/PDFs) before OCR processing.
Operations are minimal, deterministic, and preserve all invoice information.

No OCR is performed here. No Tesseract. No external services.
"""

import io
import os
import logging
from typing import Optional, Tuple, BinaryIO
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, ImageFilter
import fitz

logger = logging.getLogger(__name__)


class PreprocessingError(Exception):
    """Base exception for preprocessing errors."""
    pass


class InvalidFileError(PreprocessingError):
    """Raised when file is invalid or corrupted."""
    pass


class UnsupportedFormatError(PreprocessingError):
    """Raised when file format is not supported."""
    pass


class ImageQualityError(PreprocessingError):
    """Raised when image quality is too low for reliable OCR."""
    pass


class SupportedFormat(str, Enum):
    """Supported input formats."""
    PDF = "pdf"
    JPEG = "jpeg"
    JPG = "jpg"
    PNG = "png"
    TIFF = "tiff"
    BMP = "bmp"

    @classmethod
    def from_extension(cls, ext: str) -> "SupportedFormat":
        ext = ext.lower().lstrip(".")
        try:
            return cls(ext)
        except ValueError:
            raise UnsupportedFormatError(
                f"Unsupported format: '{ext}'. Supported: {[f.value for f in cls]}"
            )

    @classmethod
    def is_image(cls, fmt: "SupportedFormat") -> bool:
        return fmt in (cls.JPEG, cls.JPG, cls.PNG, cls.TIFF, cls.BMP)

    @classmethod
    def is_pdf(cls, fmt: "SupportedFormat") -> bool:
        return fmt == cls.PDF


@dataclass
class PreprocessingResult:
    """Result of preprocessing operation."""
    file_bytes: bytes
    file_name: str
    file_type: str
    original_size: Tuple[int, int]
    processed_size: Tuple[int, int]
    pages_processed: int
    operations_applied: list[str]

    def to_dict(self) -> dict:
        return {
            "file_name": self.file_name,
            "file_type": self.file_type,
            "original_size": self.original_size,
            "processed_size": self.processed_size,
            "pages_processed": self.pages_processed,
            "operations_applied": self.operations_applied,
        }


@dataclass
class QualityMetrics:
    """Image quality assessment metrics."""
    width: int
    height: int
    dpi: Tuple[int, int]
    is_grayscale: bool
    mean_brightness: float
    contrast_std: float
    blur_score: float
    has_text_regions: bool

    def passes_minimum_quality(self) -> bool:
        """Check if image meets minimum OCR quality thresholds."""
        if self.width < 100 or self.height < 100:
            return False
        if self.mean_brightness < 5 or self.mean_brightness > 255:
            return False
        if self.contrast_std < 3:
            return False
        if self.blur_score > 5000:
            return False
        return True


class InvoicePreprocessor:
    """
    Preprocess invoice documents for OCR.

    Operations (applied only when needed):
    - Format validation
    - PDF to image conversion (first page or all pages)
    - EXIF orientation correction
    - Safe resizing (max 4000px on longest side, min 1000px)
    - Grayscale conversion for color images
    - Mild noise reduction (only for noisy scans)
    - Contrast normalization (only for low-contrast)

    All operations are deterministic and preserve invoice content.
    """

    MAX_DIMENSION = 4000
    MIN_DIMENSION = 1000
    TARGET_DPI = 300
    MAX_PAGES = 10
    BLUR_THRESHOLD = 50
    CONTRAST_THRESHOLD = 25
    NOISE_THRESHOLD = 30

    def __init__(
        self,
        max_dimension: int = MAX_DIMENSION,
        min_dimension: int = MIN_DIMENSION,
        target_dpi: int = TARGET_DPI,
        max_pages: int = MAX_PAGES,
        apply_noise_reduction: bool = True,
        apply_contrast_normalization: bool = True,
    ):
        """
        Initialize preprocessor with configuration.

        Args:
            max_dimension: Maximum pixel dimension (prevents huge files).
            min_dimension: Minimum pixel dimension (ensures readability).
            target_dpi: Target DPI for PDF rasterization.
            max_pages: Maximum pages to process from PDF.
            apply_noise_reduction: Whether to apply mild denoising.
            apply_contrast_normalization: Whether to normalize low contrast.
        """
        self.max_dimension = max_dimension
        self.min_dimension = min_dimension
        self.target_dpi = target_dpi
        self.max_pages = max_pages
        self.apply_noise_reduction = apply_noise_reduction
        self.apply_contrast_normalization = apply_contrast_normalization

    def process_file(self, file_path: str) -> PreprocessingResult:
        """
        Process invoice file from disk.

        Args:
            file_path: Path to invoice file.

        Returns:
            PreprocessingResult with processed bytes ready for OCR.

        Raises:
            InvalidFileError: If file doesn't exist or is corrupted.
            UnsupportedFormatError: If format not supported.
            ImageQualityError: If quality too low after preprocessing.
        """
        path = Path(file_path)
        if not path.exists():
            raise InvalidFileError(f"File not found: {file_path}")
        if not path.is_file():
            raise InvalidFileError(f"Not a file: {file_path}")

        file_bytes = path.read_bytes()
        if len(file_bytes) == 0:
            raise InvalidFileError("File is empty")

        return self.process_bytes(file_bytes, path.name)

    def process_bytes(self, file_bytes: bytes, file_name: str) -> PreprocessingResult:
        """
        Process invoice from bytes.

        Args:
            file_bytes: Raw file contents.
            file_name: Original filename (used for format detection).

        Returns:
            PreprocessingResult with processed bytes ready for OCR.
        """
        file_type = SupportedFormat.from_extension(Path(file_name).suffix)

        if SupportedFormat.is_pdf(file_type):
            return self._process_pdf(file_bytes, file_name)
        else:
            return self._process_image(file_bytes, file_name, file_type)

    def _process_pdf(self, file_bytes: bytes, file_name: str) -> PreprocessingResult:
        """Convert PDF to image(s) for OCR."""
        operations = ["pdf_rasterize"]

        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception as e:
            raise InvalidFileError(f"Invalid PDF: {e}")

        if doc.page_count == 0:
            doc.close()
            raise InvalidFileError("PDF has no pages")

        page_count = min(doc.page_count, self.max_pages)
        processed_images = []
        original_sizes = []

        for page_num in range(page_count):
            page = doc[page_num]
            mat = fitz.Matrix(self.target_dpi / 72, self.target_dpi / 72)
            pix = page.get_pixmap(matrix=mat, alpha=False)

            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            original_sizes.append((img.width, img.height))

            processed_img, ops = self._process_pil_image(img)
            operations.extend(ops)
            processed_images.append(processed_img)

        doc.close()

        if not processed_images:
            raise InvalidFileError("No pages could be processed")

        if len(processed_images) == 1:
            output_bytes = self._image_to_bytes(processed_images[0], "PNG")
            processed_size = processed_images[0].size
        else:
            output_bytes = self._images_to_pdf_bytes(processed_images)
            processed_size = processed_images[0].size

        return PreprocessingResult(
            file_bytes=output_bytes,
            file_name=file_name,
            file_type="pdf" if len(processed_images) > 1 else "png",
            original_size=original_sizes[0],
            processed_size=processed_size,
            pages_processed=page_count,
            operations_applied=list(dict.fromkeys(operations)),
        )

    def _process_image(
        self, file_bytes: bytes, file_name: str, file_type: SupportedFormat
    ) -> PreprocessingResult:
        """Process single image file."""
        try:
            img = Image.open(io.BytesIO(file_bytes))
            img.load()
        except Exception as e:
            raise InvalidFileError(f"Invalid image: {e}")

        original_size = img.size
        processed_img, operations = self._process_pil_image(img)
        output_bytes = self._image_to_bytes(processed_img, "PNG")

        return PreprocessingResult(
            file_bytes=output_bytes,
            file_name=file_name,
            file_type="png",
            original_size=original_size,
            processed_size=processed_img.size,
            pages_processed=1,
            operations_applied=operations,
        )

    def _process_pil_image(self, img: Image.Image) -> Tuple[Image.Image, list[str]]:
        """Apply preprocessing operations to PIL image."""
        operations = []
        original_size = img.size

        img = self._correct_orientation(img)
        if img.size != original_size:
            operations.append("orientation_corrected")

        img = self._ensure_rgb(img)
        if img.mode != "RGB":
            operations.append("color_space_normalized")

        img = self._safe_resize(img)
        if img.size != original_size:
            operations.append("resized")

        quality = self._assess_quality(img)

        if self.apply_noise_reduction and quality.blur_score > self.BLUR_THRESHOLD:
            img = self._reduce_noise(img)
            operations.append("noise_reduced")

        if self.apply_contrast_normalization and quality.contrast_std < self.CONTRAST_THRESHOLD:
            img = self._normalize_contrast(img)
            operations.append("contrast_normalized")

        if not quality.is_grayscale:
            img = self._to_grayscale(img)
            operations.append("grayscale_converted")

        if not quality.passes_minimum_quality():
            raise ImageQualityError(
                f"Image quality too low after preprocessing: "
                f"size={quality.width}x{quality.height}, "
                f"brightness={quality.mean_brightness:.1f}, "
                f"contrast={quality.contrast_std:.1f}, "
                f"blur={quality.blur_score:.1f}"
            )

        return img, operations

    def _correct_orientation(self, img: Image.Image) -> Image.Image:
        """Correct EXIF orientation if present."""
        try:
            return ImageOps.exif_transpose(img)
        except Exception:
            return img

    def _ensure_rgb(self, img: Image.Image) -> Image.Image:
        """Ensure image is in RGB mode."""
        if img.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
            return background
        elif img.mode != "RGB":
            return img.convert("RGB")
        return img

    def _safe_resize(self, img: Image.Image) -> Image.Image:
        """Resize image within min/max bounds, preserving aspect ratio."""
        width, height = img.size
        max_dim = max(width, height)
        min_dim = min(width, height)

        if max_dim <= self.max_dimension and min_dim >= self.min_dimension:
            return img

        if max_dim > self.max_dimension:
            scale = self.max_dimension / max_dim
        elif min_dim < self.min_dimension:
            scale = self.min_dimension / min_dim
        else:
            return img

        new_width = int(width * scale)
        new_height = int(height * scale)

        return img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    def _to_grayscale(self, img: Image.Image) -> Image.Image:
        """Convert to grayscale using luminance formula."""
        return img.convert("L")

    def _reduce_noise(self, img: Image.Image) -> Image.Image:
        """Apply mild noise reduction using median filter."""
        return img.filter(ImageFilter.MedianFilter(size=3))

    def _normalize_contrast(self, img: Image.Image) -> Image.Image:
        """Normalize contrast using autocontrast (preserves relative values)."""
        return ImageOps.autocontrast(img, cutoff=1)

    def _assess_quality(self, img: Image.Image) -> QualityMetrics:
        """Assess image quality metrics."""
        gray = img.convert("L") if img.mode != "L" else img
        pixels = list(gray.getdata())
        width, height = img.size

        mean_brightness = sum(pixels) / len(pixels)
        variance = sum((p - mean_brightness) ** 2 for p in pixels) / len(pixels)
        contrast_std = variance ** 0.5

        blur_score = self._estimate_blur(gray)

        dpi = (self.target_dpi, self.target_dpi)
        try:
            dpi = img.info.get("dpi", (self.target_dpi, self.target_dpi))
        except Exception:
            pass

        has_text = self._detect_text_regions(gray)

        return QualityMetrics(
            width=width,
            height=height,
            dpi=dpi,
            is_grayscale=(img.mode == "L"),
            mean_brightness=mean_brightness,
            contrast_std=contrast_std,
            blur_score=blur_score,
            has_text_regions=has_text,
        )

    def _estimate_blur(self, img: Image.Image) -> float:
        """Estimate blur using Laplacian variance."""
        arr = np.array(img, dtype=np.float32)
        laplacian = np.abs(
            np.roll(arr, 1, axis=0) + np.roll(arr, -1, axis=0) +
            np.roll(arr, 1, axis=1) + np.roll(arr, -1, axis=1) -
            4 * arr
        )
        return float(np.var(laplacian))

    def _detect_text_regions(self, img: Image.Image) -> bool:
        """Heuristic: check for text-like horizontal edge density."""
        arr = np.array(img, dtype=np.float32)
        edges_h = np.abs(np.roll(arr, -1, axis=1) - arr)
        edges_v = np.abs(np.roll(arr, -1, axis=0) - arr)
        horizontal_density = np.mean(edges_h > 30)
        return horizontal_density > 0.05

    def _image_to_bytes(self, img: Image.Image, format: str) -> bytes:
        """Convert PIL image to bytes."""
        buf = io.BytesIO()
        img.save(buf, format=format, optimize=True)
        return buf.getvalue()

    def _images_to_pdf_bytes(self, images: list[Image.Image]) -> bytes:
        """Combine multiple images into a single PDF."""
        buf = io.BytesIO()
        if images:
            images[0].save(
                buf, format="PDF", save_all=True,
                append_images=images[1:], resolution=self.target_dpi
            )
        return buf.getvalue()


def preprocess_invoice(file_path: str, **kwargs) -> PreprocessingResult:
    """
    Convenience function to preprocess an invoice file.

    Args:
        file_path: Path to invoice file.
        **kwargs: Passed to InvoicePreprocessor constructor.

    Returns:
        PreprocessingResult with processed bytes.
    """
    preprocessor = InvoicePreprocessor(**kwargs)
    return preprocessor.process_file(file_path)


def preprocess_invoice_bytes(file_bytes: bytes, file_name: str, **kwargs) -> PreprocessingResult:
    """
    Convenience function to preprocess invoice from bytes.

    Args:
        file_bytes: Raw file contents.
        file_name: Original filename.
        **kwargs: Passed to InvoicePreprocessor constructor.

    Returns:
        PreprocessingResult with processed bytes.
    """
    preprocessor = InvoicePreprocessor(**kwargs)
    return preprocessor.process_bytes(file_bytes, file_name)