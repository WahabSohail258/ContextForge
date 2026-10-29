"""
core/database.py — Async SQLModel + SQLite database setup.

Tables: User, Conversation, Message, Document, AnalyticsEvent
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.orm import relationship, sessionmaker
from sqlmodel import Field, Relationship, SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings


# ── Engine & Session Factory ──────────────────────────────────────────────────
engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_DEBUG,
    connect_args={"check_same_thread": False},
)

AsyncSessionFactory = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# ── SQLModel table definitions ────────────────────────────────────────────────

class User(SQLModel, table=True):
    """Registered user."""
    __tablename__ = "users"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    email: str = Field(unique=True, index=True)
    username: str = Field(unique=True, index=True)
    hashed_password: str
    full_name: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    conversations: List["Conversation"] = Relationship(
        sa_relationship=relationship("Conversation", back_populates="user")
    )
    documents: List["Document"] = Relationship(
        sa_relationship=relationship("Document", back_populates="owner")
    )


class Conversation(SQLModel, table=True):
    """Chat conversation (session) belonging to a user."""
    __tablename__ = "conversations"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    title: str = "New Conversation"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: Optional[User] = Relationship(
        sa_relationship=relationship("User", back_populates="conversations")
    )
    messages: List["Message"] = Relationship(
        sa_relationship=relationship("Message", back_populates="conversation")
    )


class Message(SQLModel, table=True):
    """Individual message within a conversation."""
    __tablename__ = "messages"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    conversation_id: str = Field(foreign_key="conversations.id", index=True)
    role: str  # "user" | "assistant" | "system"
    content: str
    citations: Optional[str] = None  # JSON string of citation objects
    token_count: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    conversation: Optional[Conversation] = Relationship(
        sa_relationship=relationship("Conversation", back_populates="messages")
    )


class Document(SQLModel, table=True):
    """Uploaded document record."""
    __tablename__ = "documents"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    owner_id: str = Field(foreign_key="users.id", index=True)
    filename: str
    original_filename: str
    file_type: str  # pdf, docx, pptx, txt, png, jpg, …
    file_size: int  # bytes
    file_path: str
    status: str = "pending"  # pending | processing | ready | error
    error_message: Optional[str] = None

    # Processing metadata
    page_count: int = 0
    chunk_count: int = 0
    has_images: bool = False
    has_tables: bool = False
    ocr_applied: bool = False
    compression_ratio: float = 0.0
    summary: Optional[str] = None
    keywords: Optional[str] = None  # JSON list

    # Vector store info
    qdrant_ids: Optional[str] = None  # JSON list of Qdrant point IDs

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    owner: Optional[User] = Relationship(
        sa_relationship=relationship("User", back_populates="documents")
    )


class AnalyticsEvent(SQLModel, table=True):
    """Analytics event recorded per query."""
    __tablename__ = "analytics_events"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    user_id: Optional[str] = Field(default=None, foreign_key="users.id", index=True)
    conversation_id: Optional[str] = None
    event_type: str  # "query" | "upload" | "search"

    # Latency
    total_latency_ms: float = 0.0
    retrieval_latency_ms: float = 0.0
    llm_latency_ms: float = 0.0

    # Token metrics
    input_tokens: int = 0
    output_tokens: int = 0
    context_tokens_before: int = 0
    context_tokens_after: int = 0
    compression_ratio: float = 0.0

    # Quality
    retrieved_doc_count: int = 0
    confidence_score: float = 0.0
    critic_approved: bool = False

    # Source documents (JSON)
    source_document_ids: Optional[str] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)


# ── Database initialization ───────────────────────────────────────────────────
async def init_db() -> None:
    """Create all tables if they don't exist."""
    from app.core import skill_models  # noqa: F401 — register workbench tables
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)


# ── Dependency — async session ────────────────────────────────────────────────
async def get_session():
    """FastAPI dependency that yields an async database session."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
