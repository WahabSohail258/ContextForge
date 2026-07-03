"""
agents/orchestrator.py — Orchestrator Agent.

The entry node for both the ingestion and query graphs.
Validates input, determines routing, and logs the start of a pipeline run.
"""
from __future__ import annotations

import structlog

from app.agents.state import AgentState

logger = structlog.get_logger(__name__)


async def orchestrator_node(state: AgentState) -> AgentState:
    """
    Orchestrator Agent — pipeline entry point.

    For ingestion mode: validates document inputs, routes to document_processor.
    For query mode: validates question input, routes to retrieval_agent.

    This node is intentionally thin: it validates and routes. All heavy work
    is done in specialized downstream agents.
    """
    mode = state.get("mode", "query")

    logger.info("Orchestrator: pipeline started", mode=mode)

    if mode == "ingest":
        # Validate required ingestion fields
        if not state.get("file_path"):
            return {**state, "error": "No file_path provided for ingestion", "next_agent": "error"}
        if not state.get("document_id"):
            return {**state, "error": "No document_id provided for ingestion", "next_agent": "error"}

        logger.info(
            "Orchestrator: routing to document_processor",
            doc_id=state.get("document_id"),
            file_type=state.get("file_type"),
        )
        return {**state, "next_agent": "document_processor"}

    elif mode == "query":
        # Validate required query fields
        if not state.get("question", "").strip():
            return {**state, "error": "Empty question provided", "next_agent": "error"}

        logger.info(
            "Orchestrator: routing to retrieval_agent",
            question=state.get("question", "")[:80],
        )
        return {**state, "next_agent": "retrieval_agent"}

    else:
        return {**state, "error": f"Unknown mode: {mode}", "next_agent": "error"}
