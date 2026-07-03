"""
services/qdrant_service.py — Qdrant vector store client.

Provides:
  - Collection initialization with proper vector config
  - Batch point upsert
  - Vector similarity search with optional metadata filtering
  - Point deletion
  - Health check
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

import structlog
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.core.config import settings

logger = structlog.get_logger(__name__)


class QdrantService:
    """Async Qdrant client wrapper."""

    def __init__(self):
        self._client: Optional[AsyncQdrantClient] = None

    def _get_client(self) -> AsyncQdrantClient:
        if self._client is None:
            self._client = AsyncQdrantClient(
                host=settings.QDRANT_HOST,
                port=settings.QDRANT_PORT,
                api_key=settings.QDRANT_API_KEY or None,
                timeout=30,
            )
        return self._client

    async def initialize_collections(self) -> None:
        """Create Qdrant collections if they don't exist."""
        client = self._get_client()

        for collection_name in [
            settings.QDRANT_COLLECTION_DOCUMENTS,
            settings.QDRANT_COLLECTION_IMAGES,
        ]:
            try:
                await client.get_collection(collection_name)
                logger.info("Qdrant collection exists", collection=collection_name)
            except Exception:
                # Collection doesn't exist, create it
                await client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=settings.EMBED_DIMENSION,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info("Qdrant collection created", collection=collection_name)

    async def health_check(self) -> bool:
        """Check Qdrant connectivity."""
        client = self._get_client()
        info = await client.get_collections()
        return True

    async def upsert_points(
        self,
        collection: str,
        points: List[Dict[str, Any]],
        batch_size: int = 100,
    ) -> List[str]:
        """
        Batch upsert points into a Qdrant collection.

        Each point must have: {id, vector, payload}
        Returns list of point IDs.
        """
        client = self._get_client()
        ids = []

        for i in range(0, len(points), batch_size):
            batch = points[i : i + batch_size]
            qdrant_points = [
                PointStruct(
                    id=p["id"],
                    vector=p["vector"],
                    payload=p["payload"],
                )
                for p in batch
            ]

            await client.upsert(
                collection_name=collection,
                points=qdrant_points,
            )
            ids.extend([p["id"] for p in batch])

        return ids

    async def search(
        self,
        collection: str,
        query_vector: List[float],
        top_k: int = 10,
        score_threshold: float = 0.0,
        filter_doc_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Dense vector similarity search.

        Args:
            filter_doc_ids: If provided, only search within these document IDs.
        """
        client = self._get_client()

        search_filter = None
        if filter_doc_ids:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchAny(any=filter_doc_ids),
                    )
                ]
            )

        # Use query_points (qdrant-client >= 1.7) instead of deprecated search()
        response = await client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=top_k,
            score_threshold=score_threshold,
            query_filter=search_filter,
            with_payload=True,
        )
        results = response.points

        return [
            {
                "id": r.id,
                "score": r.score,
                "payload": r.payload,
                # Flatten common payload fields for convenience
                "text": r.payload.get("text", ""),
                "document_id": r.payload.get("document_id", ""),
                "filename": r.payload.get("filename", ""),
                "original_filename": r.payload.get("original_filename", ""),
                "page": r.payload.get("page", 0),
                "chunk_index": r.payload.get("chunk_index", 0),
                "file_type": r.payload.get("file_type", ""),
                "has_image": r.payload.get("has_image", False),
            }
            for r in results
        ]

    async def delete_points(self, collection: str, point_ids: List[str]) -> None:
        """Delete points by their IDs."""
        if not point_ids:
            return
        client = self._get_client()
        await client.delete(
            collection_name=collection,
            points_selector=models.PointIdsList(points=point_ids),
        )
        logger.info("Qdrant points deleted", collection=collection, count=len(point_ids))

    async def scroll_by_document(
        self, collection: str, document_id: str
    ) -> List[Dict[str, Any]]:
        """Retrieve all points for a specific document."""
        client = self._get_client()
        points, _ = await client.scroll(
            collection_name=collection,
            scroll_filter=Filter(
                must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
            ),
            with_payload=True,
            limit=10000,
        )
        return [{"id": p.id, "payload": p.payload} for p in points]
