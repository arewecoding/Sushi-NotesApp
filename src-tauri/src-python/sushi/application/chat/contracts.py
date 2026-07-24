"""Provider- and transport-independent chat contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


ChatScope = Literal["vault", "note"]


ChatStrategy = Literal[
    "fts5",
    "direct_recall",
    "contextual_traversal",
    "no_context",
]


@dataclass(frozen=True, slots=True)
class ChatCommand:
    query: str
    session_id: str
    scope: ChatScope = "vault"
    note_id: str | None = None
    correlation_id: str | None = None


@dataclass(frozen=True, slots=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class RetrievedEvidence:
    block_id: str
    note_id: str
    note_title: str
    excerpt: str
    relevance_score: float


@dataclass(frozen=True, slots=True)
class RetrievedContext:
    query_original: str
    query_optimized: str
    strategy: Literal["fts5", "direct_recall", "contextual_traversal"]
    prompt_context: str
    evidence: tuple[RetrievedEvidence, ...]
    blocks_retrieved: int
    blocks_reranked: int
    context_truncated: bool
    latency: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GeneratedAnswer:
    text: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class Citation:
    index: int
    note_id: str
    block_id: str
    note_title: str
    excerpt: str
    relevance_score: float


@dataclass(frozen=True, slots=True)
class RetrievalStats:
    blocks_retrieved: int
    blocks_reranked: int
    blocks_in_context: int
    context_truncated: bool


@dataclass(frozen=True, slots=True)
class TokenUsage:
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None


class ChatErrorCode(str, Enum):
    INVALID_REQUEST = "invalid_request"
    KNOWLEDGE_UNAVAILABLE = "knowledge_unavailable"
    RETRIEVAL_FAILED = "retrieval_failed"
    GENERATION_FAILED = "generation_failed"
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True, slots=True)
class ChatError:
    code: ChatErrorCode
    message: str
    retryable: bool


@dataclass(frozen=True, slots=True)
class ChatSuccess:
    status: Literal["ok"]
    run_id: str
    session_id: str
    correlation_id: str
    answer: str
    grounded: bool
    strategy: ChatStrategy
    query_original: str
    query_optimized: str
    citations: tuple[Citation, ...]
    retrieval: RetrievalStats
    model: str | None
    usage: TokenUsage | None
    latency: dict[str, float]


@dataclass(frozen=True, slots=True)
class ChatFailure:
    status: Literal["error"]
    run_id: str
    session_id: str
    correlation_id: str
    error: ChatError
    latency: dict[str, float]


ChatResult = ChatSuccess | ChatFailure
