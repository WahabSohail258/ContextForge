"""
agents/document_processor.py — Document Processing Agent.

Handles extraction of text, tables, images, and metadata from:
  PDF, DOCX, PPTX, TXT, and image files (PNG, JPG, etc.)

Uses `unstructured` as the primary extraction library with fallbacks.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

import structlog

from app.agents.state import AgentState
from app.services.document_service import DocumentService

logger = structlog.get_logger(__name__)


async def document_processor_node(state: AgentState) -> AgentState:
    """
    Document Processing Agent.

    Extracts:
    - Structured text by page
    - Tables
    - Embedded image references
    - Document metadata (page count, has_images, has_tables)

    Sets next_agent based on whether images are present.
    """
    file_path = state["file_path"]
    file_type = state.get("file_type", Path(file_path).suffix.lstrip(".").lower())
    doc_id = state["document_id"]

    logger.info("DocumentProcessor: extracting content", doc_id=doc_id, file_type=file_type)

    svc = DocumentService()

    try:
        result = await svc.extract(file_path=file_path, file_type=file_type, doc_id=doc_id)
    except Exception as exc:
        logger.error("DocumentProcessor: extraction failed", error=str(exc))
        return {**state, "error": f"Document extraction failed: {exc}", "next_agent": "error"}

    has_images = bool(result.get("extracted_images"))
    has_tables = bool(result.get("tables"))

    logger.info(
        "DocumentProcessor: extraction complete",
        doc_id=doc_id,
        pages=result.get("page_count", 0),
        images=len(result.get("extracted_images", [])),
        tables=len(result.get("tables", [])),
    )

    # Route to image_understanding if images exist, else skip to context_compression
    next_agent = "image_understanding" if has_images else "context_compression"

    return {
        **state,
        "raw_text": result.get("raw_text", ""),
        "pages": result.get("pages", []),
        "tables": result.get("tables", []),
        "page_count": result.get("page_count", 0),
        "has_images": has_images,
        "has_tables": has_tables,
        "ocr_applied": result.get("ocr_applied", False),
        "extracted_images": result.get("extracted_images", []),
        "next_agent": next_agent,
    }
