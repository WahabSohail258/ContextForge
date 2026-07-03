"""
agents/graph.py — LangGraph StateGraph wiring all agents together.

Two graphs are defined:
  1. document_graph — for document ingestion
     Orchestrator → DocumentProcessor → [ImageUnderstanding] → ContextCompression → EmbeddingAgent

  2. query_graph — for user queries
     Orchestrator → RetrievalAgent → ReasoningAgent → CriticAgent
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agents.state import AgentState
from app.agents.orchestrator import orchestrator_node
from app.agents.document_processor import document_processor_node
from app.agents.image_understanding import image_understanding_node
from app.agents.context_compression import context_compression_node
from app.agents.embedding_agent import embedding_agent_node
from app.agents.retrieval_agent import retrieval_agent_node
from app.agents.reasoning_agent import reasoning_agent_node
from app.agents.critic_agent import critic_agent_node


# ── Routing functions ─────────────────────────────────────────────────────────

def route_after_orchestrator(state: AgentState) -> str:
    """Route based on mode: ingest → document_processor, query → retrieval_agent."""
    if state.get("error"):
        return END
    return state.get("next_agent", END)


def route_after_document_processor(state: AgentState) -> str:
    """Route to image_understanding if images present, else context_compression."""
    if state.get("error"):
        return END
    return state.get("next_agent", "context_compression")


def route_after_image_understanding(state: AgentState) -> str:
    if state.get("error"):
        return END
    return "context_compression"


def route_after_retrieval(state: AgentState) -> str:
    if state.get("error"):
        return END
    return "reasoning_agent"


# ── Document Ingestion Graph ──────────────────────────────────────────────────

def build_document_graph() -> StateGraph:
    """
    Pipeline: Orchestrator → DocumentProcessor → [ImageUnderstanding] →
              ContextCompression → EmbeddingAgent → END
    """
    builder = StateGraph(AgentState)

    # Add nodes
    builder.add_node("orchestrator", orchestrator_node)
    builder.add_node("document_processor", document_processor_node)
    builder.add_node("image_understanding", image_understanding_node)
    builder.add_node("context_compression", context_compression_node)
    builder.add_node("embedding_agent", embedding_agent_node)

    # Entry point
    builder.add_edge(START, "orchestrator")

    # Conditional routing from orchestrator
    builder.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {
            "document_processor": "document_processor",
            END: END,
        },
    )

    # Conditional routing from document_processor
    builder.add_conditional_edges(
        "document_processor",
        route_after_document_processor,
        {
            "image_understanding": "image_understanding",
            "context_compression": "context_compression",
            END: END,
        },
    )

    # Linear edges
    builder.add_edge("image_understanding", "context_compression")
    builder.add_edge("context_compression", "embedding_agent")
    builder.add_edge("embedding_agent", END)

    return builder.compile()


# ── Query Graph ───────────────────────────────────────────────────────────────

def build_query_graph() -> StateGraph:
    """
    Pipeline: Orchestrator → RetrievalAgent → ReasoningAgent → CriticAgent → END
    """
    builder = StateGraph(AgentState)

    # Add nodes
    builder.add_node("orchestrator", orchestrator_node)
    builder.add_node("retrieval_agent", retrieval_agent_node)
    builder.add_node("reasoning_agent", reasoning_agent_node)
    builder.add_node("critic_agent", critic_agent_node)

    # Entry point
    builder.add_edge(START, "orchestrator")

    # Conditional routing from orchestrator
    builder.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {
            "retrieval_agent": "retrieval_agent",
            END: END,
        },
    )

    # Linear pipeline
    builder.add_edge("retrieval_agent", "reasoning_agent")
    builder.add_edge("reasoning_agent", "critic_agent")
    builder.add_edge("critic_agent", END)

    return builder.compile()


# ── Cached graph instances (singleton per process) ────────────────────────────

_document_graph = None
_query_graph = None


def get_document_graph():
    """Return a cached compiled document ingestion graph."""
    global _document_graph
    if _document_graph is None:
        _document_graph = build_document_graph()
    return _document_graph


def get_query_graph():
    """Return a cached compiled query graph."""
    global _query_graph
    if _query_graph is None:
        _query_graph = build_query_graph()
    return _query_graph
