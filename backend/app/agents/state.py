"""
agents/state.py — Shared state TypedDict flowing through all graph nodes.

The AgentState is the single source of truth passed between all agents in the
LangGraph pipeline. Both the document ingestion graph and the query graph
share this same state schema.
"""
from __future__ import annotations

from typing import Annotated, Any, Dict, List, Optional, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    """
    Unified state object shared across all agents.

    Fields are populated incrementally as the graph progresses through nodes.
    total=False means all fields are optional — agents only populate what they produce.
    """

    # ── Routing ───────────────────────────────────────────────────────────────
    mode: str            # "ingest" | "query"
    next_agent: str      # routing signal used by the orchestrator
    error: Optional[str] # set if any agent fails

    # ── Ingestion inputs ──────────────────────────────────────────────────────
    document_id: str
    file_path: str
    file_type: str       # pdf, docx, pptx, txt, png, jpg, …

    # ── Document processing outputs ───────────────────────────────────────────
    raw_text: str                       # extracted raw text
    pages: List[Dict[str, Any]]         # [{page: int, text: str}, …]
    tables: List[Dict[str, Any]]        # extracted tables as dicts
    page_count: int
    has_images: bool
    has_tables: bool
    ocr_applied: bool
    extracted_images: List[Dict[str, Any]]  # [{path: str, page: int}, …]

    # ── Image understanding outputs ───────────────────────────────────────────
    image_captions: List[Dict[str, Any]]    # [{path: str, caption: str, page: int}, …]
    image_descriptions: List[str]

    # ── Context compression outputs ───────────────────────────────────────────
    compressed_chunks: List[Dict[str, Any]] # [{text: str, metadata: dict}, …]
    document_summary: str
    keywords: List[str]
    compression_ratio: float
    context_tokens_before: int
    context_tokens_after: int

    # ── Embedding outputs ─────────────────────────────────────────────────────
    chunk_count: int
    qdrant_ids: List[str]          # IDs of upserted Qdrant points

    # ── Query inputs ──────────────────────────────────────────────────────────
    question: str
    conversation_id: str
    user_id: str
    document_ids: List[str]        # Scope retrieval to these doc IDs (empty = all)

    # ── Retrieval outputs ─────────────────────────────────────────────────────
    retrieved_chunks: List[Dict[str, Any]]
    reranked_chunks: List[Dict[str, Any]]
    citations: List[Dict[str, Any]]

    # ── Reasoning outputs ─────────────────────────────────────────────────────
    reasoning_steps: List[str]
    draft_answer: str
    final_answer: str
    streaming_token: str           # current token during streaming
    output_tokens: int

    # ── Critic outputs ────────────────────────────────────────────────────────
    critic_approved: bool
    confidence_score: float
    critic_feedback: str

    # ── Analytics ─────────────────────────────────────────────────────────────
    retrieval_latency_ms: float
    llm_latency_ms: float
    total_latency_ms: float
