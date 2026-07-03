"""
agents/embedding_agent.py — Embedding Agent.

Takes the compressed chunks produced by ContextCompressionAgent and:
  1. Generates dense vector embeddings via Sentence Transformers
  2. Upserts them into Qdrant with rich metadata payloads
  3. Returns the list of Qdrant point IDs for DB record linking
"""
from __future__ import annotations

from typing import Any, Dict, List

import structlog

from app.agents.state import AgentState
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService
from app.core.config import settings

logger = structlog.get_logger(__name__)


async def embedding_agent_node(state: AgentState) -> AgentState:
    """
    Embedding Agent.

    Input: compressed_chunks (list of {text, metadata} dicts)
    Output: qdrant_ids, chunk_count
    """
    chunks = state.get("compressed_chunks", [])
    doc_id = state.get("document_id", "unknown")

    if not chunks:
        logger.warning("EmbeddingAgent: no chunks to embed", doc_id=doc_id)
        return {**state, "qdrant_ids": [], "chunk_count": 0}

    logger.info("EmbeddingAgent: embedding chunks", doc_id=doc_id, count=len(chunks))

    import uuid

    embed_svc = EmbeddingService()
    qdrant_svc = QdrantService()

    # Extract texts for batch embedding
    texts = [c["text"] for c in chunks]
    vectors = await embed_svc.embed_batch(texts)

    # Convert doc_id to a namespace UUID (fallback to a default namespace if invalid UUID)
    try:
        namespace_uuid = uuid.UUID(doc_id)
    except ValueError:
        # Fallback namespace if doc_id is not a valid UUID string
        namespace_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, "rag-assistant")

    # Build Qdrant points with metadata
    points = []
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        metadata = chunk.get("metadata", {})
        # Generate valid, deterministic UUID
        point_uuid = str(uuid.uuid5(namespace_uuid, f"chunk_{i}"))
        point = {
            "id": point_uuid,
            "vector": vector,
            "payload": {
                "document_id": doc_id,
                "chunk_index": i,
                "text": chunk["text"],
                "page": metadata.get("page", 0),
                "filename": metadata.get("filename", ""),
                "original_filename": metadata.get("original_filename", ""),
                "file_type": metadata.get("file_type", ""),
                "has_image": metadata.get("has_image", False),
                "keywords": metadata.get("keywords", []),
                "is_summary": metadata.get("is_summary", False),
                "is_table": metadata.get("is_table", False),
                "compression_ratio": state.get("compression_ratio", 0.0),
            },
        }
        points.append(point)

    # Batch upsert to Qdrant
    qdrant_ids = await qdrant_svc.upsert_points(
        collection=settings.QDRANT_COLLECTION_DOCUMENTS,
        points=points,
    )

    logger.info("EmbeddingAgent: upserted to Qdrant", doc_id=doc_id, count=len(qdrant_ids))

    return {
        **state,
        "qdrant_ids": qdrant_ids,
        "chunk_count": len(chunks),
    }
