"""
agents/context_compression.py — Context Compression Agent.

This is the key innovation of this system. Instead of embedding raw document
text directly, this agent:

  1. Generates a document-level summary using the LLM
  2. Extracts structured metadata: keywords, entities, topics
  3. Produces a compressed JSON representation of each page chunk
  4. Measures token reduction (compression ratio)

The compressed chunks contain:
  - Condensed text (30% of original by default)
  - Semantic metadata (keywords, topics)
  - Image captions and OCR results inline
  - Structured JSON for tables

This reduces token usage in retrieval context by ~60-70% while preserving
semantically important information.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

import structlog

from app.agents.state import AgentState
from app.core.config import settings
from app.services.compression_service import CompressionService

logger = structlog.get_logger(__name__)


async def context_compression_node(state: AgentState) -> AgentState:
    """
    Context Compression Agent.

    Input: pages (enriched with image captions) + tables + raw_text
    Output: compressed_chunks, document_summary, keywords, compression_ratio
    """
    pages = state.get("pages", [])
    tables = state.get("tables", [])
    raw_text = state.get("raw_text", "")
    doc_id = state.get("document_id", "unknown")

    if not pages and not raw_text:
        logger.warning("ContextCompression: no content to compress", doc_id=doc_id)
        return {
            **state,
            "compressed_chunks": [],
            "document_summary": "",
            "keywords": [],
            "compression_ratio": 0.0,
            "context_tokens_before": 0,
            "context_tokens_after": 0,
            "next_agent": "embedding_agent",
        }

    logger.info("ContextCompression: compressing document", doc_id=doc_id, pages=len(pages))

    svc = CompressionService()

    result = await svc.compress_document(
        doc_id=doc_id,
        pages=pages,
        tables=tables,
        raw_text=raw_text,
        image_captions=state.get("image_captions", []),
        target_ratio=settings.COMPRESSION_SUMMARY_RATIO,
    )

    logger.info(
        "ContextCompression: complete",
        doc_id=doc_id,
        chunks=result["chunk_count"],
        ratio=f"{result['compression_ratio']:.2%}",
        tokens_before=result["tokens_before"],
        tokens_after=result["tokens_after"],
    )

    return {
        **state,
        "compressed_chunks": result["chunks"],
        "document_summary": result["summary"],
        "keywords": result["keywords"],
        "compression_ratio": result["compression_ratio"],
        "context_tokens_before": result["tokens_before"],
        "context_tokens_after": result["tokens_after"],
        "next_agent": "embedding_agent",
    }
