"""
services/vision_service.py — LLaVA image captioning via Ollama.

Uses the multimodal LLaVA model to generate detailed captions and descriptions
for images, diagrams, charts, and screenshots extracted from documents.
"""
from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from typing import Optional

import httpx
import structlog

from app.core.config import settings
from app.rag.prompts import IMAGE_CAPTION_PROMPT

logger = structlog.get_logger(__name__)


class VisionService:
    """Ollama LLaVA multimodal captioning service."""

    async def caption_image(self, image_path: str) -> str:
        """
        Generate a detailed caption/description for an image using LLaVA.

        Args:
            image_path: Path to the image file

        Returns:
            Natural-language description of the image
        """
        try:
            return await self._call_llava(image_path, IMAGE_CAPTION_PROMPT)
        except Exception as exc:
            logger.warning("Vision captioning failed", path=image_path, error=str(exc))
            return ""

    async def _call_llava(self, image_path: str, prompt: str) -> str:
        """
        Call the Ollama LLaVA API with an image.

        LLaVA accepts base64-encoded images in the 'images' field.
        """
        # Read and encode image
        try:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")
        except Exception as exc:
            logger.error("Failed to read image for captioning", path=image_path, error=str(exc))
            return ""

        payload = {
            "model": settings.OLLAMA_VISION_MODEL,
            "prompt": prompt,
            "images": [image_data],
            "stream": False,
            "options": {
                "temperature": 0.1,
                "num_predict": 512,
            },
        }

        url = f"{settings.OLLAMA_BASE_URL}/api/generate"

        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            result = response.json()
            return result.get("response", "").strip()

    async def describe_diagram(self, image_path: str) -> str:
        """
        Specialized prompt for technical diagrams (flowcharts, architecture diagrams, etc.)
        """
        prompt = (
            "Analyze this technical diagram in detail. Describe:\n"
            "1. The type of diagram (flowchart, architecture diagram, UML, etc.)\n"
            "2. All components, nodes, or entities shown\n"
            "3. The relationships and connections between components\n"
            "4. Any labels, annotations, or key information\n"
            "5. The overall purpose or process being illustrated\n"
            "\nBe specific and technical in your description."
        )
        return await self._call_llava(image_path, prompt)
