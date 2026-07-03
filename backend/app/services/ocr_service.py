"""
services/ocr_service.py — Tesseract OCR wrapper.

Provides async OCR with image preprocessing (contrast enhancement, denoising)
to improve accuracy on scanned documents and low-quality images.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)


class OCRService:
    """Async Tesseract OCR service with image preprocessing."""

    async def extract_text(self, image_path: str, lang: Optional[str] = None) -> str:
        """
        Extract text from an image using Tesseract OCR.

        Args:
            image_path: Path to the image file
            lang: OCR language (defaults to settings.OCR_LANGUAGE)

        Returns:
            Extracted text string
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._ocr_sync, image_path, lang or settings.OCR_LANGUAGE
        )

    def _ocr_sync(self, image_path: str, lang: str) -> str:
        """Synchronous OCR with preprocessing."""
        try:
            import pytesseract
            from PIL import Image, ImageEnhance, ImageFilter
            import numpy as np

            # Configure Tesseract path
            if settings.TESSERACT_CMD:
                pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

            # Load image
            img = Image.open(image_path).convert("RGB")

            # Preprocessing pipeline for better OCR accuracy
            img = self._preprocess_image(img)

            # Run OCR
            custom_config = r"--oem 3 --psm 6"
            text = pytesseract.image_to_string(img, lang=lang, config=custom_config)

            return text.strip()

        except ImportError:
            logger.warning("pytesseract not installed, returning empty OCR result")
            return ""
        except Exception as exc:
            logger.error("OCR extraction failed", path=image_path, error=str(exc))
            return ""

    def _preprocess_image(self, img):
        """
        Apply preprocessing to improve OCR accuracy:
        1. Convert to grayscale
        2. Enhance contrast
        3. Apply slight sharpening
        4. Denoise
        """
        from PIL import ImageEnhance, ImageFilter

        # Grayscale
        img = img.convert("L")

        # Enhance contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.0)

        # Sharpen
        img = img.filter(ImageFilter.SHARPEN)

        # Upscale if small (< 1000px) for better OCR
        w, h = img.size
        if max(w, h) < 1000:
            scale = 1000 / max(w, h)
            img = img.resize((int(w * scale), int(h * scale)))

        return img

    async def extract_table_from_image(self, image_path: str) -> str:
        """
        OCR with PSM=6 (single block, suited for tables).
        Returns raw text which is then parsed.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._table_ocr_sync, image_path
        )

    def _table_ocr_sync(self, image_path: str) -> str:
        try:
            import pytesseract
            from PIL import Image

            img = Image.open(image_path).convert("L")
            # PSM=6 assumes uniform block of text (good for tables)
            text = pytesseract.image_to_string(img, config="--oem 3 --psm 6")
            return text.strip()
        except Exception as exc:
            logger.warning("Table OCR failed", path=image_path, error=str(exc))
            return ""
