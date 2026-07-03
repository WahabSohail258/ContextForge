"""
services/embedding_service.py — Sentence Transformers embedding service.

Provides:
  - Singleton model loading (loaded once at startup)
  - Batch embedding for documents
  - Single query embedding
  - Async wrappers around sync torch operations
"""
from __future__ import annotations

import asyncio
from typing import List

import numpy as np
import structlog
from sentence_transformers import SentenceTransformer

from app.core.config import settings

logger = structlog.get_logger(__name__)


class EmbeddingService:
    """
    Sentence Transformer embedding service.

    Usage:
        svc = EmbeddingService()
        await svc.initialize()      # call once at startup
        vectors = await svc.embed_batch(["text1", "text2"])
        query_vec = await svc.embed_query("my question")
    """

    _model: SentenceTransformer | None = None

    async def initialize(self) -> None:
        """Load the model into memory (blocking, run once at startup)."""
        if EmbeddingService._model is None:
            logger.info("Loading embedding model", model=settings.EMBED_MODEL)
            loop = asyncio.get_event_loop()
            EmbeddingService._model = await loop.run_in_executor(
                None,
                lambda: SentenceTransformer(
                    settings.EMBED_MODEL,
                    device=settings.EMBED_DEVICE,
                ),
            )
            logger.info("Embedding model loaded successfully")

    async def shutdown(self) -> None:
        """Release model resources."""
        EmbeddingService._model = None

    def _get_model(self) -> SentenceTransformer:
        if EmbeddingService._model is None:
            # Lazy load if initialize() was not called
            logger.warning("Lazy-loading embedding model (initialize() not called)")
            EmbeddingService._model = SentenceTransformer(
                settings.EMBED_MODEL,
                device=settings.EMBED_DEVICE,
            )
        return EmbeddingService._model

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a batch of texts.
        Returns a list of float vectors (one per text).
        """
        if not texts:
            return []

        model = self._get_model()
        loop = asyncio.get_event_loop()

        def _encode():
            vectors = model.encode(
                texts,
                batch_size=settings.EMBED_BATCH_SIZE,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return vectors.tolist()

        return await loop.run_in_executor(None, _encode)

    async def embed_query(self, query: str) -> List[float]:
        """
        Embed a single query string.
        Returns a float vector.
        """
        vectors = await self.embed_batch([query])
        return vectors[0] if vectors else []

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return settings.EMBED_DIMENSION
