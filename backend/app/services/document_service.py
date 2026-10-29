"""
services/document_service.py — Multi-format document extraction service.

Supported formats:
  PDF  — pypdf + unstructured + pdf2image for scanned docs
  DOCX — python-docx
  PPTX — python-pptx
  TXT  — plain text
  Images (PNG, JPG, etc.) — OCR via Tesseract
"""
from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import structlog

from app.services.ocr_service import OCRService

logger = structlog.get_logger(__name__)


class DocumentService:
    """Routes files to the appropriate extractor based on file type."""

    async def extract(
        self,
        file_path: str,
        file_type: str,
        doc_id: str,
    ) -> Dict[str, Any]:
        """
        Main extraction entry point.

        Returns:
            {
                raw_text: str,
                pages: [{page: int, text: str}],
                tables: [dict],
                page_count: int,
                has_images: bool,
                ocr_applied: bool,
                extracted_images: [{path: str, page: int}],
            }
        """
        ft = file_type.lower().lstrip(".")

        if ft == "pdf":
            return await self._extract_pdf(file_path, doc_id)
        elif ft == "docx":
            return await self._extract_docx(file_path, doc_id)
        elif ft == "pptx":
            return await self._extract_pptx(file_path, doc_id)
        elif ft == "txt":
            return await self._extract_txt(file_path)
        elif ft in ("png", "jpg", "jpeg", "gif", "bmp", "tiff", "webp"):
            return await self._extract_image(file_path, doc_id)
        else:
            # Fallback to unstructured
            return await self._extract_unstructured(file_path, doc_id)

    # ── PDF ───────────────────────────────────────────────────────────────────

    async def _extract_pdf(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._extract_pdf_sync, file_path, doc_id)

    def _extract_pdf_sync(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        from pypdf import PdfReader
        import pypdf

        pages = []
        tables = []
        raw_text_parts = []
        extracted_images = []
        ocr_applied = False

        try:
            reader = PdfReader(file_path)
            page_count = len(reader.pages)

            image_dir = Path(file_path).parent / f"{doc_id}_images"
            image_dir.mkdir(exist_ok=True)

            for page_num, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""

                # If page has very little text, it might be a scanned page
                if len(text.strip()) < 50:
                    # Try pdf2image + OCR
                    try:
                        from pdf2image import convert_from_path
                        from app.services.ocr_service import OCRService

                        images = convert_from_path(
                            file_path, first_page=page_num, last_page=page_num, dpi=300
                        )
                        if images:
                            img_path = str(image_dir / f"page_{page_num}.png")
                            images[0].save(img_path)

                            ocr_svc = OCRService()
                            # Synchronous OCR for now (called from sync context)
                            import pytesseract
                            from PIL import Image
                            img = Image.open(img_path)
                            text = pytesseract.image_to_string(img, lang="eng")
                            ocr_applied = True

                            extracted_images.append({"path": img_path, "page": page_num})
                    except Exception as e:
                        logger.warning("PDF OCR failed for page", page=page_num, error=str(e))

                # Extract images embedded in page
                try:
                    for img_obj in page.images:
                        img_path = str(image_dir / f"page_{page_num}_img_{len(extracted_images)}.png")
                        with open(img_path, "wb") as f:
                            f.write(img_obj.data)
                        extracted_images.append({"path": img_path, "page": page_num})
                except Exception:
                    pass

                pages.append({"page": page_num, "text": text})
                raw_text_parts.append(text)

        except Exception as exc:
            logger.error("PDF extraction failed", path=file_path, error=str(exc))
            raise

        return {
            "raw_text": "\n\n".join(raw_text_parts),
            "pages": pages,
            "tables": tables,
            "page_count": page_count,
            "has_images": bool(extracted_images),
            "has_tables": bool(tables),
            "ocr_applied": ocr_applied,
            "extracted_images": extracted_images,
        }

    # ── DOCX ──────────────────────────────────────────────────────────────────

    async def _extract_docx(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._extract_docx_sync, file_path, doc_id)

    def _extract_docx_sync(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        from docx import Document as DocxDocument
        from docx.oxml.ns import qn
        import zipfile

        doc = DocxDocument(file_path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        tables_data = []

        for table in doc.tables:
            table_dict = {
                "rows": [[cell.text for cell in row.cells] for row in table.rows]
            }
            tables_data.append(table_dict)

        # Extract embedded images
        image_dir = Path(file_path).parent / f"{doc_id}_images"
        image_dir.mkdir(exist_ok=True)
        extracted_images = []

        try:
            with zipfile.ZipFile(file_path, "r") as z:
                for name in z.namelist():
                    if name.startswith("word/media/"):
                        ext = Path(name).suffix.lower()
                        if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp"):
                            img_path = str(image_dir / Path(name).name)
                            with open(img_path, "wb") as f:
                                f.write(z.read(name))
                            extracted_images.append({"path": img_path, "page": 1})
        except Exception as e:
            logger.warning("DOCX image extraction failed", error=str(e))

        full_text = "\n".join(paragraphs)
        return {
            "raw_text": full_text,
            "pages": [{"page": 1, "text": full_text}],
            "tables": tables_data,
            "page_count": 1,
            "has_images": bool(extracted_images),
            "has_tables": bool(tables_data),
            "ocr_applied": False,
            "extracted_images": extracted_images,
        }

    # ── PPTX ──────────────────────────────────────────────────────────────────

    async def _extract_pptx(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._extract_pptx_sync, file_path, doc_id)

    def _extract_pptx_sync(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        from pptx import Presentation
        from pptx.util import Inches

        prs = Presentation(file_path)
        pages = []
        tables = []
        raw_parts = []
        image_dir = Path(file_path).parent / f"{doc_id}_images"
        image_dir.mkdir(exist_ok=True)
        extracted_images = []

        for slide_num, slide in enumerate(prs.slides, start=1):
            texts = []
            for shape in slide.shapes:
                if shape.has_table:
                    tables.append({
                        "rows": [[cell.text for cell in row.cells] for row in shape.table.rows]
                    })
                if hasattr(shape, "text") and shape.text.strip():
                    texts.append(shape.text)

                # Extract images from slides
                if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE
                    try:
                        img = shape.image
                        ext = img.ext
                        img_path = str(image_dir / f"slide_{slide_num}_img_{len(extracted_images)}.{ext}")
                        with open(img_path, "wb") as f:
                            f.write(img.blob)
                        extracted_images.append({"path": img_path, "page": slide_num})
                    except Exception:
                        pass

            slide_text = "\n".join(texts)
            pages.append({"page": slide_num, "text": slide_text})
            raw_parts.append(slide_text)

        return {
            "raw_text": "\n\n".join(raw_parts),
            "pages": pages,
            "tables": tables,
            "page_count": len(prs.slides),
            "has_images": bool(extracted_images),
            "has_tables": bool(tables),
            "ocr_applied": False,
            "extracted_images": extracted_images,
        }

    # ── TXT ───────────────────────────────────────────────────────────────────

    async def _extract_txt(self, file_path: str) -> Dict[str, Any]:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()

        return {
            "raw_text": text,
            "pages": [{"page": 1, "text": text}],
            "tables": [],
            "page_count": 1,
            "has_images": False,
            "has_tables": False,
            "ocr_applied": False,
            "extracted_images": [],
        }

    # ── Image files ───────────────────────────────────────────────────────────

    async def _extract_image(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        """For image uploads: run OCR and treat as single page."""
        from app.services.ocr_service import OCRService
        ocr_svc = OCRService()
        text = await ocr_svc.extract_text(file_path)

        return {
            "raw_text": text,
            "pages": [{"page": 1, "text": text}],
            "tables": [],
            "page_count": 1,
            "has_images": True,
            "has_tables": False,
            "ocr_applied": True,
            "extracted_images": [{"path": file_path, "page": 1}],
        }

    # ── Fallback: unstructured ────────────────────────────────────────────────

    async def _extract_unstructured(self, file_path: str, doc_id: str) -> Dict[str, Any]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._extract_unstructured_sync, file_path)

    def _extract_unstructured_sync(self, file_path: str) -> Dict[str, Any]:
        try:
            from unstructured.partition.auto import partition

            elements = partition(filename=file_path)
            texts = [str(e) for e in elements if str(e).strip()]
            full_text = "\n".join(texts)

            return {
                "raw_text": full_text,
                "pages": [{"page": 1, "text": full_text}],
                "tables": [],
                "page_count": 1,
                "has_images": False,
                "has_tables": False,
                "ocr_applied": False,
                "extracted_images": [],
            }
        except Exception as exc:
            raise RuntimeError(f"Unstructured extraction failed: {exc}") from exc
