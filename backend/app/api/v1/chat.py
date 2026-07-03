"""
api/v1/chat.py — Chat with streaming SSE responses and conversation history.

Routes:
  POST /v1/chat/                    — standard (non-streaming) chat
  POST /v1/chat/stream              — streaming SSE chat
  GET  /v1/chat/conversations       — list user's conversations
  POST /v1/chat/conversations       — create new conversation
  GET  /v1/chat/conversations/{id}  — get conversation with messages
  DELETE /v1/chat/conversations/{id}— delete conversation
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime
from typing import AsyncIterator, List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.core.database import AnalyticsEvent, Conversation, Message, User, get_session
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/chat", tags=["Chat"])
logger = structlog.get_logger(__name__)


# ── Request / Response schemas ────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    document_ids: Optional[List[str]] = None  # Scope retrieval to specific docs
    stream: bool = False


class CitationSchema(BaseModel):
    document_id: str
    filename: str
    page: int
    chunk: str
    score: float


class ChatResponse(BaseModel):
    message_id: str
    conversation_id: str
    answer: str
    citations: List[CitationSchema]
    confidence_score: float
    token_count: int
    latency_ms: float


class ConversationResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    citations: Optional[List[dict]]
    token_count: int
    created_at: datetime


# ── Helper: ensure conversation exists ───────────────────────────────────────

async def _get_or_create_conversation(
    conversation_id: Optional[str],
    user: User,
    first_message: str,
    session: AsyncSession,
) -> Conversation:
    if conversation_id:
        result = await session.exec(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
            )
        )
        conv = result.first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return conv

    # Auto-generate title from first ~50 chars of message
    title = first_message[:50] + ("…" if len(first_message) > 50 else "")
    conv = Conversation(user_id=user.id, title=title)
    session.add(conv)
    await session.flush()
    return conv


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/stream")
async def stream_chat(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Streaming chat endpoint using Server-Sent Events (SSE).
    Runs the full RAG pipeline and streams tokens as they are generated.
    """
    from app.agents.graph import get_query_graph

    conv = await _get_or_create_conversation(
        body.conversation_id, user, body.message, session
    )

    # Persist user message
    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=body.message,
    )
    session.add(user_msg)
    await session.flush()

    start_time = time.perf_counter()

    async def event_generator() -> AsyncIterator[dict]:
        full_answer = ""
        citations = []
        confidence = 0.0
        token_count = 0

        try:
            yield {"event": "start", "data": json.dumps({"conversation_id": conv.id})}

            graph = get_query_graph()
            async for chunk in graph.astream(
                {
                    "question": body.message,
                    "conversation_id": conv.id,
                    "user_id": user.id,
                    "document_ids": body.document_ids or [],
                    "mode": "query",
                },
                stream_mode="values",
            ):
                if "streaming_token" in chunk:
                    token = chunk["streaming_token"]
                    full_answer += token
                    token_count += 1
                    yield {
                        "event": "token",
                        "data": json.dumps({"token": token}),
                    }

                if "citations" in chunk and chunk["citations"]:
                    citations = chunk["citations"]

                if "confidence_score" in chunk:
                    confidence = chunk["confidence_score"]

            # Persist assistant message
            assistant_msg = Message(
                conversation_id=conv.id,
                role="assistant",
                content=full_answer,
                citations=json.dumps(citations),
                token_count=token_count,
            )
            session.add(assistant_msg)

            latency_ms = (time.perf_counter() - start_time) * 1000

            # Record analytics
            event = AnalyticsEvent(
                user_id=user.id,
                conversation_id=conv.id,
                event_type="query",
                total_latency_ms=latency_ms,
                output_tokens=token_count,
                confidence_score=confidence,
                retrieved_doc_count=len(citations),
            )
            session.add(event)
            await session.commit()

            yield {
                "event": "done",
                "data": json.dumps({
                    "message_id": assistant_msg.id,
                    "citations": citations,
                    "confidence_score": confidence,
                    "latency_ms": latency_ms,
                }),
            }

        except Exception as exc:
            logger.error("Stream error", error=str(exc), conv_id=conv.id)
            yield {"event": "error", "data": json.dumps({"error": str(exc)})}

    return EventSourceResponse(event_generator())


@router.post("/", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Non-streaming chat — returns the full response at once."""
    from app.agents.graph import get_query_graph

    conv = await _get_or_create_conversation(
        body.conversation_id, user, body.message, session
    )

    user_msg = Message(
        conversation_id=conv.id, role="user", content=body.message
    )
    session.add(user_msg)
    await session.flush()

    start_time = time.perf_counter()

    graph = get_query_graph()
    state = await graph.ainvoke({
        "question": body.message,
        "conversation_id": conv.id,
        "user_id": user.id,
        "document_ids": body.document_ids or [],
        "mode": "query",
    })

    answer = state.get("final_answer", "I could not generate an answer.")
    citations = state.get("citations", [])
    confidence = state.get("confidence_score", 0.0)
    latency_ms = (time.perf_counter() - start_time) * 1000

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        citations=json.dumps(citations),
        token_count=state.get("output_tokens", 0),
    )
    session.add(assistant_msg)

    event = AnalyticsEvent(
        user_id=user.id,
        conversation_id=conv.id,
        event_type="query",
        total_latency_ms=latency_ms,
        output_tokens=state.get("output_tokens", 0),
        confidence_score=confidence,
        retrieved_doc_count=len(citations),
        compression_ratio=state.get("compression_ratio", 0.0),
    )
    session.add(event)
    await session.commit()

    return ChatResponse(
        message_id=assistant_msg.id,
        conversation_id=conv.id,
        answer=answer,
        citations=[CitationSchema(**c) for c in citations] if citations else [],
        confidence_score=confidence,
        token_count=assistant_msg.token_count,
        latency_ms=latency_ms,
    )


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all conversations for the current user, newest first."""
    result = await session.exec(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    )
    convs = result.all()

    responses = []
    for conv in convs:
        msg_result = await session.exec(
            select(Message).where(Message.conversation_id == conv.id)
        )
        msg_count = len(msg_result.all())
        responses.append(ConversationResponse(
            id=conv.id,
            title=conv.title,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            message_count=msg_count,
        ))
    return responses


@router.post("/conversations", response_model=ConversationResponse, status_code=201)
async def create_conversation(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Explicitly create a new conversation."""
    conv = Conversation(user_id=user.id, title="New Conversation")
    session.add(conv)
    await session.flush()
    return ConversationResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0,
    )


@router.get("/conversations/{conv_id}", response_model=dict)
async def get_conversation(
    conv_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a conversation with all its messages."""
    result = await session.exec(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == user.id
        )
    )
    conv = result.first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg_result = await session.exec(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at.asc())
    )
    messages = msg_result.all()

    return {
        "id": conv.id,
        "title": conv.title,
        "created_at": conv.created_at,
        "updated_at": conv.updated_at,
        "messages": [
            MessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                citations=json.loads(m.citations) if m.citations else None,
                token_count=m.token_count,
                created_at=m.created_at,
            )
            for m in messages
        ],
    }


@router.delete("/conversations/{conv_id}", status_code=204)
async def delete_conversation(
    conv_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete a conversation and all its messages."""
    result = await session.exec(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == user.id
        )
    )
    conv = result.first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Delete messages first
    msg_result = await session.exec(
        select(Message).where(Message.conversation_id == conv_id)
    )
    for msg in msg_result.all():
        await session.delete(msg)

    await session.delete(conv)
    logger.info("Conversation deleted", conv_id=conv_id, user_id=user.id)
