"""Typed results produced by the RAG retrieval and synthesis pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field

from sushi.domains.rag.context import AssembledContext


@dataclass(frozen=True, slots=True)
class RagEvidence:
    """One note block that was actually included in model context."""

    block_id: str
    note_id: str
    note_path: str
    content: str
    block_type: str
    relevance_score: float


@dataclass(frozen=True, slots=True)
class RagRetrievalResult:
    """Retrieval output before an answer provider is called."""

    query_original: str
    query_optimized: str
    strategy: str
    context: AssembledContext
    evidence: tuple[RagEvidence, ...]
    blocks_retrieved: int
    blocks_reranked: int
    latency: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Compatibility result from a complete retrieve-and-synthesize query."""

    answer: str
    strategy: str
    query_original: str
    query_optimized: str
    blocks_retrieved: int
    blocks_reranked: int
    blocks_in_context: int
    context_truncated: bool
    llm_model: str
    llm_usage: dict
    latency: dict[str, float] = field(default_factory=dict)
    evidence: tuple[RagEvidence, ...] = ()
