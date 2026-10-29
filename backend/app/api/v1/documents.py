"""
api/v1/documents.py — Document upload, management, and status endpoints.

Routes:
  POST   /v1/documents/upload       — upload one or more files
  GET    /v1/documents              — list all documents for current user
  GET    /v1/documents/{id}         — get document details
  DELETE /v1/documents/{id}         — delete document + embeddings
  GET    /v1/documents/{id}/status  — get processing status
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import structlog
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import BaseModel
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.database import Document, User, get_session
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/documents", tags=["Documents"])
logger = structlog.get_logger(__name__)


# ── Response schemas ──────────────────────────────────────────────────────────

class DocumentResponse(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    status: str
    page_count: int
    chunk_count: int
    has_images: bool
    has_tables: bool
    ocr_applied: bool
    compression_ratio: float
    summary: Optional[str]
    keywords: Optional[List[str]]
    created_at: datetime
    updated_at: datetime


class UploadResponse(BaseModel):
    uploaded: List[DocumentResponse]
    failed: List[dict]


def _doc_to_response(doc: Document) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        filename=doc.filename,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        status=doc.status,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        has_images=doc.has_images,
        has_tables=doc.has_tables,
        ocr_applied=doc.ocr_applied,
        compression_ratio=doc.compression_ratio,
        summary=doc.summary,
        keywords=json.loads(doc.keywords) if doc.keywords else None,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


# ── Background processing ─────────────────────────────────────────────────────

async def process_document_background(doc_id: str, file_path: str, file_type: str):
    """
    Background task: runs the full document processing pipeline.
    Orchestrator → DocumentProcessor → ImageUnderstanding →
    ContextCompression → EmbeddingAgent
    """
    from app.core.database import AsyncSessionFactory

    async with AsyncSessionFactory() as session:
        result = await session.exec(select(Document).where(Document.id == doc_id))
        doc = result.first()
        if not doc:
            return

        doc.status = "processing"
        doc.updated_at = datetime.utcnow()
        session.add(doc)
        await session.commit()

        try:
            if settings.ENABLE_RAG:
                from app.agents.graph import get_document_graph
                graph = get_document_graph()
                state = await graph.ainvoke({
                    "document_id": doc_id,
                    "file_path": file_path,
                    "file_type": file_type,
                    "mode": "ingest",
                })
                if state.get("error"):
                    raise RuntimeError(state["error"])
            else:
                from app.services.document_service import DocumentService
                state = await DocumentService().extract(file_path, file_type, doc_id)

            # Update document with processing results
            doc.status = "ready"
            doc.page_count = state.get("page_count", 0)
            doc.chunk_count = state.get("chunk_count", 0)
            doc.has_images = state.get("has_images", False)
            doc.has_tables = state.get("has_tables", False)
            doc.ocr_applied = state.get("ocr_applied", False)
            doc.compression_ratio = state.get("compression_ratio", 0.0)
            doc.summary = state.get("document_summary", "")
            doc.keywords = json.dumps(state.get("keywords", []))
            doc.qdrant_ids = json.dumps(state.get("qdrant_ids", []))
            doc.updated_at = datetime.utcnow()
            logger.info("Document processing complete", doc_id=doc_id)

        except Exception as exc:
            doc.status = "error"
            doc.error_message = str(exc)
            doc.updated_at = datetime.utcnow()
            logger.error("Document processing failed", doc_id=doc_id, error=str(exc))

        session.add(doc)
        await session.commit()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Upload one or more documents for processing.
    Files are saved immediately; processing runs asynchronously in the background.
    """
    upload_dir = Path(settings.UPLOAD_DIR) / user.id
    upload_dir.mkdir(parents=True, exist_ok=True)

    uploaded: List[DocumentResponse] = []
    failed: List[dict] = []
    tasks_to_schedule = []

    for file in files:
        ext = Path(file.filename).suffix.lstrip(".").lower()

        # Validate extension
        if ext not in settings.supported_extensions_list:
            failed.append({"filename": file.filename, "reason": f"Unsupported file type: .{ext}"})
            continue

        # Read and validate size
        content = await file.read()
        if len(content) > settings.max_upload_bytes:
            failed.append({
                "filename": file.filename,
                "reason": f"File too large (max {settings.MAX_UPLOAD_SIZE_MB}MB)",
            })
            continue

        # Save to disk
        doc_id = str(uuid.uuid4())
        safe_name = f"{doc_id}.{ext}"
        file_path = upload_dir / safe_name

        with open(file_path, "wb") as f:
            f.write(content)

        # Create DB record
        doc = Document(
            id=doc_id,
            owner_id=user.id,
            filename=safe_name,
            original_filename=file.filename,
            file_type=ext,
            file_size=len(content),
            file_path=str(file_path),
            status="pending",
        )
        session.add(doc)
        uploaded.append(_doc_to_response(doc))
        tasks_to_schedule.append((doc_id, str(file_path), ext))
        logger.info("File uploaded", doc_id=doc_id, filename=file.filename, size=len(content))

    await session.commit()

    for doc_id, file_path_str, ext in tasks_to_schedule:
        background_tasks.add_task(
            process_document_background, doc_id, file_path_str, ext
        )

    return UploadResponse(uploaded=uploaded, failed=failed)


@router.get("", response_model=List[DocumentResponse])
async def list_documents(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all documents belonging to the current user."""
    result = await session.exec(
        select(Document)
        .where(Document.owner_id == user.id)
        .order_by(Document.created_at.desc())
    )
    docs = result.all()
    return [_doc_to_response(d) for d in docs]


@router.get("/{doc_id}", response_model=DocumentResponse)
async def get_document(
    doc_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get details of a specific document."""
    result = await session.exec(
        select(Document).where(Document.id == doc_id, Document.owner_id == user.id)
    )
    doc = result.first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return _doc_to_response(doc)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete a document, its file, and its Qdrant embeddings."""
    result = await session.exec(
        select(Document).where(Document.id == doc_id, Document.owner_id == user.id)
    )
    doc = result.first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from Qdrant
    if doc.qdrant_ids:
        try:
            from app.services.qdrant_service import QdrantService
            qdrant = QdrantService()
            ids = json.loads(doc.qdrant_ids)
            await qdrant.delete_points(settings.QDRANT_COLLECTION_DOCUMENTS, ids)
        except Exception as e:
            logger.warning("Failed to delete Qdrant points", error=str(e))

    # Delete file from disk
    try:
        if os.path.exists(doc.file_path):
            os.remove(doc.file_path)
    except Exception as e:
        logger.warning("Failed to delete file", path=doc.file_path, error=str(e))

    await session.delete(doc)
    logger.info("Document deleted", doc_id=doc_id)


@router.get("/{doc_id}/status")
async def get_document_status(
    doc_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Lightweight status check endpoint for polling."""
    result = await session.exec(
        select(Document).where(Document.id == doc_id, Document.owner_id == user.id)
    )
    doc = result.first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "status": doc.status,
        "error": doc.error_message,
        "chunk_count": doc.chunk_count,
    }
