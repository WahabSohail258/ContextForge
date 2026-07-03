"""
agents/retrieval_agent.py — Retrieval Agent.

For a given query:
  1. Embeds the query using Sentence Transformers
  2. Performs hybrid retrieval (dense + BM25 sparse)
  3. Applies cross-encoder re-ranking
  4. Builds structured citation objects
  5. Compresses retrieved context before passing to reasoning
"""
from __future__ import annotations

import time
from typing import Any, Dict, List

import structlog

from app.agents.state import AgentState
from app.core.config import settings
from app.rag.retriever import HybridRetriever

logger = structlog.get_logger(__name__)


async def retrieval_agent_node(state: AgentState) -> AgentState:
    """
    Retrieval Agent.

    Input: question, document_ids (optional scope)
    Output: retrieved_chunks, reranked_chunks, citations
    """
    question = state.get("question", "")
    doc_ids = state.get("document_ids", [])

    logger.info("RetrievalAgent: retrieving", question=question[:80], scoped_docs=len(doc_ids))

    t0 = time.perf_counter()

    retriever = HybridRetriever()
    # Use higher top_k when scoped to specific docs so we get more candidates
    effective_top_k = settings.TOP_K_RETRIEVE + 5 if doc_ids else settings.TOP_K_RETRIEVE
    # Raise threshold to 0.35 to filter out low-relevance chunks that cause hallucinations
    chunks = await retriever.retrieve(
        query=question,
        top_k=effective_top_k,
        document_ids=doc_ids if doc_ids else None,
        score_threshold=0.35,
    )

    retrieval_ms = (time.perf_counter() - t0) * 1000

    if not chunks:
        logger.warning("RetrievalAgent: no chunks retrieved", question=question[:80])
        return {
            **state,
            "retrieved_chunks": [],
            "reranked_chunks": [],
            "citations": [],
            "retrieval_latency_ms": retrieval_ms,
            "next_agent": "reasoning_agent",
        }

    # Build citation objects
    citations = []
    for chunk in chunks:
        payload = chunk.get("payload", chunk)
        citations.append({
            "document_id": payload.get("document_id", ""),
            "filename": payload.get("filename", ""),
            "original_filename": payload.get("original_filename", payload.get("filename", "")),
            "page": payload.get("page", 0),
            "chunk": payload.get("text", "")[:300],
            "score": round(chunk.get("score", 0.0), 4),
            "chunk_index": payload.get("chunk_index", 0),
        })

    logger.info(
        "RetrievalAgent: complete",
        chunks=len(chunks),
        latency_ms=f"{retrieval_ms:.1f}",
    )

    return {
        **state,
        "retrieved_chunks": chunks,
        "reranked_chunks": chunks,  # Reranker is applied inside HybridRetriever
        "citations": citations,
        "retrieval_latency_ms": retrieval_ms,
        "next_agent": "reasoning_agent",
    }
