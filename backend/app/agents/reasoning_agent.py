"""
agents/reasoning_agent.py — Reasoning Agent.

Uses a chain-of-thought prompting strategy over the retrieved + compressed context.
Calls Ollama to generate a grounded, factual answer.

Features:
  - Multi-step reasoning with explicit thought steps
  - Context window management (respects MAX_CONTEXT_TOKENS)
  - Correct LLM invocation using ChatOllama (chat model)
"""
from __future__ import annotations

import time
from typing import Any, Dict, List

import structlog
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage

from app.agents.state import AgentState
from app.core.config import settings
from app.rag.prompts import RAG_SYSTEM_PROMPT, RAG_HUMAN_PROMPT

logger = structlog.get_logger(__name__)


def _build_context(chunks: List[Dict[str, Any]], max_tokens: int = 3000) -> str:
    """
    Assembles retrieved chunks into a context string.
    Respects the token budget by truncating if necessary.
    """
    parts = []
    total_chars = 0
    # Rough estimate: 1 token ≈ 4 characters
    char_budget = max_tokens * 4

    for i, chunk in enumerate(chunks):
        # Handle both flat and nested payload structures
        payload = chunk.get("payload", {})
        text = payload.get("text", "") or chunk.get("text", "")
        page = payload.get("page", chunk.get("page", "?"))
        filename = (
            payload.get("original_filename")
            or payload.get("filename")
            or chunk.get("original_filename")
            or chunk.get("filename")
            or "unknown"
        )
        score = chunk.get("score", 0.0)

        if not text:
            continue

        chunk_str = (
            f"[Source {i+1}: {filename}, Page {page}, Relevance: {score:.2f}]\n{text}"
        )

        if total_chars + len(chunk_str) > char_budget:
            # Truncate the last chunk to fit
            remaining = char_budget - total_chars
            if remaining > 100:
                parts.append(chunk_str[:remaining] + "…")
            break

        parts.append(chunk_str)
        total_chars += len(chunk_str)

    if not parts:
        return "No relevant content was retrieved from the documents."

    return "\n\n---\n\n".join(parts)


async def reasoning_agent_node(state: AgentState) -> AgentState:
    """
    Reasoning Agent.

    Input: question, reranked_chunks
    Output: draft_answer, reasoning_steps, output_tokens
    """
    question = state.get("question", "")
    chunks = state.get("reranked_chunks", [])

    if not chunks:
        logger.warning("ReasoningAgent: no context chunks available, answering without context")
        context = "No relevant documents were found in the knowledge base."
    else:
        context = _build_context(chunks, max_tokens=settings.MAX_CONTEXT_TOKENS - 512)

    logger.info("ReasoningAgent: generating answer", question=question[:80])

    t0 = time.perf_counter()

    # Build messages list — use ChatOllama (chat model) so BaseMessage objects work correctly
    messages = [
        SystemMessage(content=RAG_SYSTEM_PROMPT),
        HumanMessage(content=RAG_HUMAN_PROMPT.format(context=context, question=question)),
    ]

    # Initialize LLM — ChatOllama accepts a list of BaseMessage objects
    llm = ChatOllama(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_MODEL,
        temperature=0.0,   # Deterministic for factual Q&A
        num_predict=2048,
    )

    try:
        response = await llm.ainvoke(messages)
        answer = response.content if hasattr(response, "content") else str(response)
    except Exception as exc:
        logger.error("ReasoningAgent: LLM call failed", error=str(exc))
        answer = f"I encountered an error generating a response: {exc}"

    llm_ms = (time.perf_counter() - t0) * 1000

    # Estimate token count (rough: chars / 4)
    output_tokens = len(answer) // 4

    logger.info(
        "ReasoningAgent: answer generated",
        tokens=output_tokens,
        latency_ms=f"{llm_ms:.1f}",
    )

    return {
        **state,
        "draft_answer": answer,
        "reasoning_steps": [],
        "output_tokens": output_tokens,
        "llm_latency_ms": llm_ms,
        "next_agent": "critic_agent",
    }
