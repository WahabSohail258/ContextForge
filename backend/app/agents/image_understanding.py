"""
agents/image_understanding.py — Image Understanding Agent.

For each extracted image/diagram:
  1. Runs OCR (Tesseract) to extract any text in the image
  2. Sends the image to LLaVA (via Ollama) for captioning and description
  3. Appends captions and OCR text to the document's text corpus

This enriches the embedding content so visual information becomes searchable.
"""
from __future__ import annotations

from typing import Any, Dict, List

import structlog

from app.agents.state import AgentState
from app.services.ocr_service import OCRService
from app.services.vision_service import VisionService

logger = structlog.get_logger(__name__)


async def image_understanding_node(state: AgentState) -> AgentState:
    """
    Image Understanding Agent.

    Processes each image extracted from the document:
    - OCR: extracts embedded text
    - LLaVA captioning: generates natural-language description
    
    Results are merged back into the page text so they are included
    in the compression and embedding steps.
    """
    images = state.get("extracted_images", [])
    if not images:
        logger.info("ImageUnderstanding: no images to process, skipping")
        return {**state, "image_captions": [], "next_agent": "context_compression"}

    ocr_svc = OCRService()
    vision_svc = VisionService()

    captions: List[Dict[str, Any]] = []
    pages = list(state.get("pages", []))

    logger.info("ImageUnderstanding: processing images", count=len(images))

    for img_info in images:
        img_path = img_info.get("path", "")
        page_num = img_info.get("page", 0)

        if not img_path:
            continue

        ocr_text = ""
        caption = ""

        # 1. OCR
        try:
            ocr_text = await ocr_svc.extract_text(img_path)
        except Exception as e:
            logger.warning("OCR failed for image", path=img_path, error=str(e))

        # 2. Vision captioning (LLaVA)
        try:
            caption = await vision_svc.caption_image(img_path)
        except Exception as e:
            logger.warning("Vision captioning failed", path=img_path, error=str(e))

        captions.append({
            "path": img_path,
            "page": page_num,
            "ocr_text": ocr_text,
            "caption": caption,
        })

        # Inject OCR + caption text into the corresponding page
        enrichment = ""
        if caption:
            enrichment += f"\n[IMAGE CAPTION: {caption}]"
        if ocr_text:
            enrichment += f"\n[IMAGE TEXT: {ocr_text}]"

        # Find and enrich the matching page
        matched = False
        for p in pages:
            if p.get("page") == page_num:
                p["text"] = p.get("text", "") + enrichment
                matched = True
                break
        if not matched and enrichment:
            pages.append({"page": page_num, "text": enrichment})

    logger.info("ImageUnderstanding: complete", captions=len(captions))

    return {
        **state,
        "image_captions": captions,
        "pages": pages,
        "next_agent": "context_compression",
    }
