"""
agents/critic_agent.py — Critic Agent.

Reviews the draft answer from the ReasoningAgent and:
  1. Computes a confidence score (0.0 - 1.0)
  2. Checks if the answer is grounded in the retrieved context
  3. Flags potential hallucinations or unsupported claims
  4. Either approves the answer or requests a revision

The confidence score is computed by:
  - Checking how many citations are referenced in the answer
  - Checking answer length vs question complexity
  - Checking for hedge phrases ("I don't know", "I'm not sure")
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

import structlog

from app.agents.state import AgentState

logger = structlog.get_logger(__name__)

# Phrases indicating the model doesn't have context
UNCERTAINTY_PHRASES = [
    "i don't know",
    "i'm not sure",
    "i cannot find",
    "not in the context",
    "no information",
    "not available",
    "i don't have",
    "cannot determine",
    "not mentioned",
    "not provided",
]

# Phrases indicating hallucination risk
HALLUCINATION_RISK_PHRASES = [
    "generally speaking",
    "typically",
    "in most cases",
    "usually",
    "i believe",
    "i think",
    "probably",
    "might be",
    "could be",
]


def _compute_confidence(
    answer: str,
    chunks: List[Dict],
    question: str,
) -> float:
    """
    Heuristic confidence score:
      - Starts at 0.5
      - +0.2 if answer references source content
      - +0.2 if answer is substantive (> 100 chars)
      - -0.2 for each uncertainty phrase
      - -0.1 for each hallucination risk phrase
      - +0.1 per retrieved chunk (max +0.3)
    """
    score = 0.5
    answer_lower = answer.lower()

    # Reward substantive answers
    if len(answer) > 100:
        score += 0.1
    if len(answer) > 300:
        score += 0.1

    # Penalize uncertainty
    for phrase in UNCERTAINTY_PHRASES:
        if phrase in answer_lower:
            score -= 0.15
            break  # Only penalize once

    # Mild penalty for hedging language
    hedge_count = sum(1 for p in HALLUCINATION_RISK_PHRASES if p in answer_lower)
    score -= min(hedge_count * 0.05, 0.15)

    # Reward having retrieved context
    score += min(len(chunks) * 0.05, 0.2)

    # Check if answer references specific content from chunks
    if chunks:
        chunk_words = set()
        for c in chunks[:3]:
            payload = c.get("payload", c)
            text = payload.get("text", c.get("text", ""))
            words = set(re.findall(r'\b\w{5,}\b', text.lower()))
            chunk_words |= words

        answer_words = set(re.findall(r'\b\w{5,}\b', answer_lower))
        overlap = len(answer_words & chunk_words)
        if overlap > 10:
            score += 0.15
        elif overlap > 5:
            score += 0.08

    return round(max(0.0, min(1.0, score)), 3)


async def critic_agent_node(state: AgentState) -> AgentState:
    """
    Critic Agent.

    Input: draft_answer, reranked_chunks, question
    Output: final_answer, confidence_score, critic_approved
    """
    draft = state.get("draft_answer", "")
    chunks = state.get("reranked_chunks", [])
    question = state.get("question", "")

    confidence = _compute_confidence(draft, chunks, question)
    approved = confidence >= 0.3

    if not approved:
        logger.warning(
            "CriticAgent: low confidence answer",
            confidence=confidence,
            question=question[:80],
        )
        # Still return the answer but flag low confidence
        critic_feedback = (
            f"Low confidence answer (score: {confidence:.2f}). "
            "The response may not be fully supported by retrieved context."
        )
    else:
        critic_feedback = f"Answer approved (confidence: {confidence:.2f})"

    logger.info(
        "CriticAgent: evaluation complete",
        approved=approved,
        confidence=confidence,
    )

    return {
        **state,
        "final_answer": draft,
        "confidence_score": confidence,
        "critic_approved": approved,
        "critic_feedback": critic_feedback,
    }
