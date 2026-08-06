from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


class RunRequest(BaseModel):
    """Base request for an orchestrated agent run."""

    message: str = Field(..., description="The user's prompt or task.")
    session_id: str = Field(default_factory=lambda: _new_id("session"), description="Conversation/Session ID.")
    correlation_id: str | None = Field(default=None, description="Optional client-provided correlation ID.")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary client metadata.")


class RunResponse(BaseModel):
    """Base response for an orchestrated agent run."""

    run_id: str = Field(..., description="Unique ID for this specific run execution.")
    session_id: str = Field(..., description="Conversation/Session ID.")
    correlation_id: str | None = Field(default=None, description="Optional correlation ID for tracing.")
    status: str = Field(..., description="Run status: 'completed', 'failed', 'cancelled'.")
    output_text: str = Field(default="", description="The final text output from the agent.")
    summary: str | None = Field(default=None, description="Short summary of the result.")
    error_code: str | None = Field(default=None, description="Error code if status is failed.")
    data: dict[str, Any] = Field(default_factory=dict, description="Arbitrary return metadata.")


RunStreamEventType = Literal["started", "output_text_delta", "completed", "failed"]


class RunStreamEvent(BaseModel):
    """Normalized streaming event emitted by the orchestrator shell."""

    type: RunStreamEventType = Field(..., description="Streaming lifecycle event type.")
    run_id: str = Field(..., description="Unique ID for this specific run execution.")
    session_id: str = Field(..., description="Conversation/Session ID.")
    correlation_id: str | None = Field(default=None, description="Optional correlation ID for tracing.")
    text_delta: str = Field(default="", description="Incremental text emitted by the agent.")
    output_text: str = Field(default="", description="The final text output once the run completes.")
    error_code: str | None = Field(default=None, description="Error code if the stream fails.")
    data: dict[str, Any] = Field(default_factory=dict, description="Arbitrary stream metadata.")
