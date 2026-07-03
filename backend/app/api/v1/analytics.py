"""
api/v1/analytics.py — Analytics dashboard data endpoints.

Routes:
  GET /v1/analytics/dashboard  — aggregated metrics for the dashboard
  GET /v1/analytics/events     — raw event stream with pagination
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlmodel import func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.database import AnalyticsEvent, Document, Message, User, get_session
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/analytics", tags=["Analytics"])
logger = structlog.get_logger(__name__)


class MetricSummary(BaseModel):
    total_queries: int
    total_documents: int
    total_messages: int
    avg_latency_ms: float
    avg_confidence_score: float
    avg_compression_ratio: float
    total_input_tokens: int
    total_output_tokens: int


class LatencyDataPoint(BaseModel):
    timestamp: str
    total_latency_ms: float
    retrieval_latency_ms: float
    llm_latency_ms: float


class CompressionDataPoint(BaseModel):
    timestamp: str
    compression_ratio: float
    tokens_before: int
    tokens_after: int


class ConfidenceDistribution(BaseModel):
    range: str  # e.g. "0.0-0.2"
    count: int


class TopDocument(BaseModel):
    document_id: str
    filename: str
    retrieval_count: int


class DashboardResponse(BaseModel):
    summary: MetricSummary
    latency_trend: List[LatencyDataPoint]
    compression_trend: List[CompressionDataPoint]
    confidence_distribution: List[ConfidenceDistribution]
    top_documents: List[TopDocument]
    recent_queries: List[dict]


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    days: int = Query(default=7, ge=1, le=90),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Aggregated analytics for the dashboard.
    Covers the last `days` days of activity for the current user.
    """
    since = datetime.utcnow() - timedelta(days=days)

    # ── Raw events query ───────────────────────────────────────────────────
    events_result = await session.exec(
        select(AnalyticsEvent)
        .where(
            AnalyticsEvent.user_id == user.id,
            AnalyticsEvent.created_at >= since,
        )
        .order_by(AnalyticsEvent.created_at.desc())
    )
    events = events_result.all()

    # ── Documents ─────────────────────────────────────────────────────────
    docs_result = await session.exec(
        select(Document).where(Document.owner_id == user.id)
    )
    docs = docs_result.all()

    # ── Messages ──────────────────────────────────────────────────────────
    # Count assistant messages (queries) across all conversations
    # (simplified for SQLite compatibility)
    msgs_result = await session.exec(
        select(Message).where(Message.role == "assistant")
    )
    all_messages = msgs_result.all()

    # ── Aggregate summary ─────────────────────────────────────────────────
    query_events = [e for e in events if e.event_type == "query"]
    total_queries = len(query_events)
    avg_latency = (
        sum(e.total_latency_ms for e in query_events) / total_queries
        if total_queries else 0.0
    )
    avg_confidence = (
        sum(e.confidence_score for e in query_events) / total_queries
        if total_queries else 0.0
    )
    avg_compression = (
        sum(e.compression_ratio for e in query_events) / total_queries
        if total_queries else 0.0
    )

    summary = MetricSummary(
        total_queries=total_queries,
        total_documents=len(docs),
        total_messages=len(all_messages),
        avg_latency_ms=round(avg_latency, 2),
        avg_confidence_score=round(avg_confidence, 3),
        avg_compression_ratio=round(avg_compression, 3),
        total_input_tokens=sum(e.input_tokens for e in events),
        total_output_tokens=sum(e.output_tokens for e in events),
    )

    # ── Latency trend (last N events) ─────────────────────────────────────
    latency_trend = [
        LatencyDataPoint(
            timestamp=e.created_at.isoformat(),
            total_latency_ms=e.total_latency_ms,
            retrieval_latency_ms=e.retrieval_latency_ms,
            llm_latency_ms=e.llm_latency_ms,
        )
        for e in sorted(query_events, key=lambda x: x.created_at)[-50:]
    ]

    # ── Compression trend ─────────────────────────────────────────────────
    compression_trend = [
        CompressionDataPoint(
            timestamp=e.created_at.isoformat(),
            compression_ratio=e.compression_ratio,
            tokens_before=e.context_tokens_before,
            tokens_after=e.context_tokens_after,
        )
        for e in sorted(query_events, key=lambda x: x.created_at)[-50:]
        if e.compression_ratio > 0
    ]

    # ── Confidence distribution ───────────────────────────────────────────
    buckets = {"0.0-0.2": 0, "0.2-0.4": 0, "0.4-0.6": 0, "0.6-0.8": 0, "0.8-1.0": 0}
    for e in query_events:
        s = e.confidence_score
        if s < 0.2:
            buckets["0.0-0.2"] += 1
        elif s < 0.4:
            buckets["0.2-0.4"] += 1
        elif s < 0.6:
            buckets["0.4-0.6"] += 1
        elif s < 0.8:
            buckets["0.6-0.8"] += 1
        else:
            buckets["0.8-1.0"] += 1

    confidence_distribution = [
        ConfidenceDistribution(range=k, count=v) for k, v in buckets.items()
    ]

    # ── Top retrieved documents ───────────────────────────────────────────
    doc_counts: dict[str, int] = {}
    for e in query_events:
        if e.source_document_ids:
            import json
            try:
                ids = json.loads(e.source_document_ids)
                for did in ids:
                    doc_counts[did] = doc_counts.get(did, 0) + 1
            except Exception:
                pass

    doc_map = {d.id: d for d in docs}
    top_docs = sorted(doc_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    top_documents = [
        TopDocument(
            document_id=did,
            filename=doc_map.get(did, Document(filename="unknown", original_filename="unknown", file_type="", file_size=0, file_path="", owner_id="")).original_filename,
            retrieval_count=count,
        )
        for did, count in top_docs
        if did in doc_map
    ]

    # ── Recent queries ────────────────────────────────────────────────────
    recent_queries = [
        {
            "id": e.id,
            "timestamp": e.created_at.isoformat(),
            "latency_ms": e.total_latency_ms,
            "confidence": e.confidence_score,
            "retrieved_docs": e.retrieved_doc_count,
            "compression_ratio": e.compression_ratio,
        }
        for e in query_events[:10]
    ]

    return DashboardResponse(
        summary=summary,
        latency_trend=latency_trend,
        compression_trend=compression_trend,
        confidence_distribution=confidence_distribution,
        top_documents=top_documents,
        recent_queries=recent_queries,
    )


@router.get("/events")
async def list_events(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    event_type: Optional[str] = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Paginated raw analytics events."""
    query = select(AnalyticsEvent).where(AnalyticsEvent.user_id == user.id)
    if event_type:
        query = query.where(AnalyticsEvent.event_type == event_type)

    query = query.order_by(AnalyticsEvent.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.exec(query)
    events = result.all()

    return {"page": page, "page_size": page_size, "events": events}
