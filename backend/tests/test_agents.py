"""
tests/test_agents.py — Unit tests for each LangGraph agent.
"""
from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agents.state import AgentState
from app.agents.orchestrator import orchestrator_node
from app.agents.critic_agent import critic_agent_node, _compute_confidence


# ── Orchestrator tests ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_orchestrator_routes_ingest():
    state: AgentState = {
        "mode": "ingest",
        "file_path": "/tmp/test.pdf",
        "document_id": "doc-123",
        "file_type": "pdf",
    }
    result = await orchestrator_node(state)
    assert result["next_agent"] == "document_processor"
    assert "error" not in result or result.get("error") is None


@pytest.mark.asyncio
async def test_orchestrator_routes_query():
    state: AgentState = {
        "mode": "query",
        "question": "What is machine learning?",
    }
    result = await orchestrator_node(state)
    assert result["next_agent"] == "retrieval_agent"


@pytest.mark.asyncio
async def test_orchestrator_rejects_empty_question():
    state: AgentState = {
        "mode": "query",
        "question": "   ",
    }
    result = await orchestrator_node(state)
    assert result.get("error") is not None
    assert result["next_agent"] == "error"


@pytest.mark.asyncio
async def test_orchestrator_rejects_missing_file_path():
    state: AgentState = {
        "mode": "ingest",
        "document_id": "doc-123",
        "file_type": "pdf",
    }
    result = await orchestrator_node(state)
    assert result.get("error") is not None


@pytest.mark.asyncio
async def test_orchestrator_unknown_mode():
    state: AgentState = {"mode": "unknown"}
    result = await orchestrator_node(state)
    assert result["next_agent"] == "error"


# ── Critic agent tests ────────────────────────────────────────────────────────

def test_confidence_high_for_good_answer():
    chunks = [
        {"text": "Machine learning is a subset of artificial intelligence", "score": 0.9},
        {"text": "Neural networks are used for deep learning tasks", "score": 0.85},
        {"text": "Gradient descent optimizes model parameters", "score": 0.8},
    ]
    answer = (
        "Machine learning is a subset of artificial intelligence that enables computers to "
        "learn from data. Neural networks are commonly used for deep learning tasks and "
        "gradient descent is used to optimize model parameters during training."
    )
    score = _compute_confidence(answer, chunks, "What is machine learning?")
    assert score >= 0.5, f"Expected score >= 0.5, got {score}"


def test_confidence_low_for_uncertain_answer():
    chunks = []
    answer = "I don't know the answer to this question. I'm not sure about this topic."
    score = _compute_confidence(answer, chunks, "What is X?")
    assert score <= 0.4, f"Expected score <= 0.4, got {score}"


def test_confidence_range():
    answer = "The answer is 42."
    score = _compute_confidence(answer, [], "question")
    assert 0.0 <= score <= 1.0


@pytest.mark.asyncio
async def test_critic_approves_good_answer():
    state: AgentState = {
        "draft_answer": (
            "Machine learning uses statistical algorithms to enable computers to learn "
            "from experience. Common algorithms include neural networks and decision trees."
        ),
        "reranked_chunks": [
            {"text": "statistical algorithms machine learning experience", "score": 0.9}
        ],
        "question": "What is machine learning?",
    }
    result = await critic_agent_node(state)
    assert "confidence_score" in result
    assert "final_answer" in result
    assert result["final_answer"] == state["draft_answer"]
    assert 0.0 <= result["confidence_score"] <= 1.0


@pytest.mark.asyncio
async def test_critic_flags_low_confidence():
    state: AgentState = {
        "draft_answer": "I don't know.",
        "reranked_chunks": [],
        "question": "Complex question?",
    }
    result = await critic_agent_node(state)
    assert result["confidence_score"] < 0.5
