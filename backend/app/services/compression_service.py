"""
services/compression_service.py — Context Compression Service.

Core algorithm:
  1. Chunk each page into overlapping segments
  2. For each chunk > 200 tokens: summarize via LLM
  3. Extract keywords using LLM
  4. Produce compressed JSON representation
  5. Track token reduction (compression_ratio)
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Dict, List, Optional

import structlog
from langchain_ollama import OllamaLLM

from app.core.config import settings
from app.rag.prompts import (
    COMPRESSION_SYSTEM_PROMPT,
    COMPRESSION_HUMAN_PROMPT,
    KEYWORD_EXTRACTION_PROMPT,
)

logger = structlog.get_logger(__name__)


def _count_tokens(text: str) -> int:
    """Rough token count: words / 0.75 (≈ 1.33 words per token)."""
    return max(1, len(text.split()) * 4 // 3)


def _chunk_text(text: str, chunk_size: int = 512, overlap: int = 64) -> List[str]:
    """Split text into overlapping character-based chunks."""
    if not text.strip():
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        start += chunk_size - overlap

    return chunks


class CompressionService:
    """LLM-powered context compression service."""

    def __init__(self):
        self._llm = OllamaLLM(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.OLLAMA_MODEL,
            temperature=0.1,
            num_predict=512,
        )

    async def compress_document(
        self,
        doc_id: str,
        pages: List[Dict[str, Any]],
        tables: List[Dict[str, Any]],
        raw_text: str,
        image_captions: List[Dict[str, Any]],
        target_ratio: float = 0.3,
    ) -> Dict[str, Any]:
        """
        Compress a full document into semantically rich chunks.

        Returns:
            {
                chunks: [{text, metadata}],
                summary: str,
                keywords: [str],
                compression_ratio: float,
                tokens_before: int,
                tokens_after: int,
                chunk_count: int,
            }
        """
        tokens_before = _count_tokens(raw_text)
        chunks_out: List[Dict[str, Any]] = []

        # 1. Process pages
        for page_info in pages:
            page_num = page_info.get("page", 0)
            page_text = page_info.get("text", "")

            if not page_text.strip():
                continue

            page_chunks = _chunk_text(
                page_text,
                chunk_size=settings.CHUNK_SIZE,
                overlap=settings.CHUNK_OVERLAP,
            )

            for i, chunk_text in enumerate(page_chunks):
                chunk_tokens = _count_tokens(chunk_text)

                # Compress long chunks
                if chunk_tokens > 200:
                    compressed = await self._summarize_chunk(chunk_text, target_ratio)
                else:
                    compressed = chunk_text

                chunks_out.append({
                    "text": compressed,
                    "metadata": {
                        "page": page_num,
                        "chunk_index": i,
                        "original_tokens": chunk_tokens,
                        "compressed_tokens": _count_tokens(compressed),
                        "is_summary": chunk_tokens > 200,
                        "is_table": False,
                        "has_image": False,
                        "document_id": doc_id,
                    },
                })

        # 2. Process tables (convert to text representation)
        for ti, table in enumerate(tables):
            table_text = self._table_to_text(table)
            if table_text:
                chunks_out.append({
                    "text": f"[TABLE]\n{table_text}",
                    "metadata": {
                        "page": 0,
                        "chunk_index": ti,
                        "original_tokens": _count_tokens(table_text),
                        "compressed_tokens": _count_tokens(table_text),
                        "is_summary": False,
                        "is_table": True,
                        "has_image": False,
                        "document_id": doc_id,
                    },
                })

        # 3. Add image caption chunks
        for cap_info in image_captions:
            caption = cap_info.get("caption", "")
            ocr_text = cap_info.get("ocr_text", "")
            if caption or ocr_text:
                combined = ""
                if caption:
                    combined += f"[IMAGE: {caption}]"
                if ocr_text:
                    combined += f"\n[IMAGE TEXT: {ocr_text}]"

                chunks_out.append({
                    "text": combined,
                    "metadata": {
                        "page": cap_info.get("page", 0),
                        "chunk_index": 0,
                        "is_summary": False,
                        "is_table": False,
                        "has_image": True,
                        "document_id": doc_id,
                    },
                })

        # 4. Generate document-level summary
        summary = await self._generate_summary(raw_text[:4000])

        # 5. Extract keywords
        keywords = await self._extract_keywords(raw_text[:2000])

        # 6. Add summary as a special chunk
        if summary:
            chunks_out.insert(0, {
                "text": f"[DOCUMENT SUMMARY]\n{summary}",
                "metadata": {
                    "page": 0,
                    "chunk_index": -1,
                    "is_summary": True,
                    "is_table": False,
                    "has_image": False,
                    "document_id": doc_id,
                    "keywords": keywords,
                },
            })

        # 7. Compute compression ratio
        compressed_text = " ".join(c["text"] for c in chunks_out)
        tokens_after = _count_tokens(compressed_text)
        compression_ratio = 1.0 - (tokens_after / tokens_before) if tokens_before > 0 else 0.0

        return {
            "chunks": chunks_out,
            "summary": summary,
            "keywords": keywords,
            "compression_ratio": max(0.0, compression_ratio),
            "tokens_before": tokens_before,
            "tokens_after": tokens_after,
            "chunk_count": len(chunks_out),
        }

    async def _summarize_chunk(self, text: str, target_ratio: float) -> str:
        """Summarize a single text chunk using the LLM."""
        try:
            prompt = (
                COMPRESSION_SYSTEM_PROMPT.format(target_ratio=target_ratio)
                + "\n\n"
                + COMPRESSION_HUMAN_PROMPT.format(text=text)
            )
            result = await self._llm.ainvoke(prompt)
            return result.strip() if result.strip() else text
        except Exception as exc:
            logger.warning("Chunk summarization failed", error=str(exc))
            # Fallback: truncate to target_ratio
            target_chars = int(len(text) * target_ratio)
            return text[:max(target_chars, 200)]

    async def _generate_summary(self, text: str) -> str:
        """Generate a document-level summary."""
        if not text.strip():
            return ""
        try:
            prompt = (
                "Summarize the following document in 3-5 sentences. "
                "Focus on the main topics, key findings, and purpose:\n\n"
                f"{text}\n\nSummary:"
            )
            result = await self._llm.ainvoke(prompt)
            return result.strip()
        except Exception as exc:
            logger.warning("Document summary failed", error=str(exc))
            return ""

    async def _extract_keywords(self, text: str) -> List[str]:
        """Extract keywords using the LLM."""
        if not text.strip():
            return []
        try:
            prompt = KEYWORD_EXTRACTION_PROMPT.format(text=text)
            result = await self._llm.ainvoke(prompt)
            # Parse JSON array
            cleaned = result.strip()
            # Find JSON array in response
            match = re.search(r'\[.*?\]', cleaned, re.DOTALL)
            if match:
                keywords = json.loads(match.group())
                return [str(k) for k in keywords[:20]]
        except Exception as exc:
            logger.warning("Keyword extraction failed", error=str(exc))
        return []

    def _table_to_text(self, table: Dict[str, Any]) -> str:
        """Convert a table dict to a readable text representation."""
        rows = table.get("rows", [])
        if not rows:
            return ""

        lines = []
        for row in rows:
            lines.append(" | ".join(str(cell) for cell in row))

        return "\n".join(lines)
