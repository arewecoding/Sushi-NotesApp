"""Provider-agnostic contracts for Sushi's chat-first agent runtime."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


AgentResultStatus = Literal["ok", "error"]
AgentStreamEventType = Literal["started", "delta", "completed", "error"]


@dataclass(frozen=True, slots=True)
class AgentChatTurn:
    """One persisted turn inside an agent conversation session."""

    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class AgentChatRequest:
    """One user-to-agent chat turn issued by the application layer."""

    message: str
    session_id: str
    correlation_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgentChatResult:
    """Normalized result for one agent chat turn."""

    status: AgentResultStatus
    run_id: str
    session_id: str
    correlation_id: str
    output_text: str
    assistant_name: str
    summary: str | None = None
    model: str | None = None
    error_code: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgentStreamEvent:
    """Normalized streaming event for one application-level agent run."""

    type: AgentStreamEventType
    run_id: str
    session_id: str
    correlation_id: str
    assistant_name: str
    text_delta: str = ""
    output_text: str = ""
    model: str | None = None
    error_code: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
