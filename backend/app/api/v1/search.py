"""
api/v1/search.py — Semantic and hybrid search endpoints.

Routes:
  POST /v1/search/semantic   — dense vector search
  POST /v1/search/hybrid     — combined dense + sparse BM25 search
"""
from __future__ import annotations

from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.database import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/search", tags=["Search"])
logger = structlog.get_logger(__name__)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=10, ge=1, le=50)
    document_ids: Optional[List[str]] = None  # scope to specific docs
    score_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    search_type: str = "hybrid"  # "dense" | "sparse" | "hybrid"


class SearchResult(BaseModel):
    document_id: str
    filename: str
    original_filename: str
    chunk_text: str
    score: float
    page: Optional[int]
    chunk_index: int
    has_image: bool
    file_type: str


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total: int
    search_type: str


@router.post("/semantic", response_model=SearchResponse)
async def semantic_search(
    body: SearchRequest,
    user: User = Depends(get_current_user),
):
    """
    Pure dense vector search over the Qdrant collection.
    Returns semantically similar chunks ranked by cosine similarity.
    """
    from app.services.qdrant_service import QdrantService
    from app.services.embedding_service import EmbeddingService

    embed_svc = EmbeddingService()
    qdrant_svc = QdrantService()

    query_vector = await embed_svc.embed_query(body.query)

    raw_results = await qdrant_svc.search(
        collection=__import__("app.core.config", fromlist=["settings"]).settings.QDRANT_COLLECTION_DOCUMENTS,
        query_vector=query_vector,
        top_k=body.top_k,
        score_threshold=body.score_threshold,
        filter_doc_ids=body.document_ids,
    )

    results = [
        SearchResult(
            document_id=r["document_id"],
            filename=r["filename"],
            original_filename=r.get("original_filename", r["filename"]),
            chunk_text=r["text"],
            score=r["score"],
            page=r.get("page"),
            chunk_index=r.get("chunk_index", 0),
            has_image=r.get("has_image", False),
            file_type=r.get("file_type", "unknown"),
        )
        for r in raw_results
    ]

    return SearchResponse(
        query=body.query,
        results=results,
        total=len(results),
        search_type="dense",
    )


@router.post("/hybrid", response_model=SearchResponse)
async def hybrid_search(
    body: SearchRequest,
    user: User = Depends(get_current_user),
):
    """
    Hybrid search combining dense vector search + BM25 sparse retrieval.
    Results are fused using Reciprocal Rank Fusion (RRF).
    """
    from app.rag.retriever import HybridRetriever
    from app.core.config import settings

    retriever = HybridRetriever()
    results_raw = await retriever.retrieve(
        query=body.query,
        top_k=body.top_k,
        document_ids=body.document_ids,
        score_threshold=body.score_threshold,
    )

    results = [
        SearchResult(
            document_id=r["document_id"],
            filename=r["filename"],
            original_filename=r.get("original_filename", r["filename"]),
            chunk_text=r["text"],
            score=r["score"],
            page=r.get("page"),
            chunk_index=r.get("chunk_index", 0),
            has_image=r.get("has_image", False),
            file_type=r.get("file_type", "unknown"),
        )
        for r in results_raw
    ]

    return SearchResponse(
        query=body.query,
        results=results,
        total=len(results),
        search_type="hybrid",
    )
