"""
rag/retriever.py — Hybrid retrieval combining dense (Qdrant) + sparse (BM25).

Algorithm:
  1. Dense: embed query → Qdrant cosine search → top-k results
  2. Sparse: BM25 keyword search over cached chunk texts
  3. Fusion: Reciprocal Rank Fusion (RRF) to merge both ranked lists
  4. Re-rank: optional cross-encoder scoring on top-N fused results

RRF formula: score(d) = Σ 1 / (k + rank(d, list_i))
where k=60 is the smoothing constant.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import structlog

from app.core.config import settings
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService

logger = structlog.get_logger(__name__)

# RRF smoothing constant
RRF_K = 60


def _reciprocal_rank_fusion(
    ranked_lists: List[List[Dict[str, Any]]],
    key: str = "id",
) -> List[Dict[str, Any]]:
    """
    Merge multiple ranked result lists using Reciprocal Rank Fusion.

    Each item in a ranked list must have `key` field for deduplication.
    """
    scores: Dict[str, float] = {}
    items: Dict[str, Dict] = {}

    for ranked_list in ranked_lists:
        for rank, item in enumerate(ranked_list):
            item_id = str(item.get(key, rank))
            rrf_score = 1.0 / (RRF_K + rank + 1)
            scores[item_id] = scores.get(item_id, 0.0) + rrf_score
            items[item_id] = item

    # Sort by fused score descending
    sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    result = []
    for item_id in sorted_ids:
        item = items[item_id].copy()
        item["score"] = scores[item_id]
        result.append(item)

    return result


class HybridRetriever:
    """
    Hybrid retriever combining Qdrant dense search + BM25 sparse retrieval.
    Uses Reciprocal Rank Fusion (RRF) to merge results.
    """

    def __init__(self):
        self._embed_svc = EmbeddingService()
        self._qdrant_svc = QdrantService()

    async def retrieve(
        self,
        query: str,
        top_k: int = 10,
        document_ids: Optional[List[str]] = None,
        score_threshold: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Hybrid retrieval.

        1. Dense vector search via Qdrant
        2. BM25 sparse retrieval on cached chunks
        3. RRF fusion
        4. Return top_k results

        Args:
            query: User query string
            top_k: Number of results to return after fusion
            document_ids: If provided, scope search to these document IDs
            score_threshold: Minimum score for dense results
        """
        # ── 1. Dense retrieval ────────────────────────────────────────────
        query_vector = await self._embed_svc.embed_query(query)
        dense_results = await self._qdrant_svc.search(
            collection=settings.QDRANT_COLLECTION_DOCUMENTS,
            query_vector=query_vector,
            top_k=top_k * 2,  # Retrieve more than needed for fusion
            score_threshold=score_threshold,
            filter_doc_ids=document_ids,
        )

        # ── 2. BM25 sparse retrieval ──────────────────────────────────────
        sparse_results = await self._bm25_search(
            query=query,
            dense_results=dense_results,
            top_k=top_k * 2,
        )

        # ── 3. RRF Fusion ─────────────────────────────────────────────────
        if sparse_results:
            fused = _reciprocal_rank_fusion(
                [dense_results, sparse_results], key="id"
            )
        else:
            fused = dense_results

        # ── 4. Return top_k ───────────────────────────────────────────────
        final = fused[:top_k]
        logger.debug(
            "HybridRetriever: results",
            dense=len(dense_results),
            sparse=len(sparse_results),
            fused=len(fused),
            returned=len(final),
        )
        return final

    async def _bm25_search(
        self,
        query: str,
        dense_results: List[Dict[str, Any]],
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        BM25 search over the texts from the dense results (as a proxy for
        the full corpus). In a production system, you'd maintain a BM25 index
        over all document chunks.
        """
        try:
            from rank_bm25 import BM25Okapi

            if not dense_results:
                return []

            # Tokenize corpus (the dense result texts)
            corpus = [r.get("text", "").lower().split() for r in dense_results]
            query_tokens = query.lower().split()

            if not any(corpus):
                return []

            bm25 = BM25Okapi(corpus)
            scores = bm25.get_scores(query_tokens)

            # Pair results with BM25 scores and sort
            scored = sorted(
                zip(dense_results, scores), key=lambda x: x[1], reverse=True
            )

            return [
                {**item, "score": float(score)}
                for item, score in scored[:top_k]
                if score > 0
            ]

        except ImportError:
            logger.warning("rank_bm25 not installed, skipping sparse retrieval")
            return []
        except Exception as exc:
            logger.warning("BM25 search failed", error=str(exc))
            return []
