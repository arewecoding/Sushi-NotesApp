"""Application runtime boundary for Sushi's chat-first agent baseline."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from sushi.application.agents.contracts import AgentChatRequest, AgentChatResult
from sushi.application.agents.instruction_loader import InstructionLoader
from sushi.application.agents.sessions import (
    AgentConversationStore,
    InMemoryAgentConversationStore,
    render_history,
)
from sushi.domains.agents.system.agent.agent.common.schemas import RunRequest
from sushi.domains.agents.system.agent.agent.settings import Settings

if TYPE_CHECKING:
    from sushi.domains.agents.system.agent.agent.agents.orchestrator.agent import (
        OrchestratorAgent,
    )


class OrchestratorRunner(Protocol):
    async def run(
        self,
        request: RunRequest,
        *,
        instructions: str | None = None,
    ): ...


class AgentRuntime:
    """Own the app-facing contract for a single assistant chat runtime."""

    def __init__(
        self,
        settings: Settings,
        *,
        orchestrator: OrchestratorRunner | None = None,
        instruction_loader: InstructionLoader | None = None,
        conversations: AgentConversationStore | None = None,
        history_limit: int = 12,
        max_session_chars: int = 128,
    ) -> None:
        self._settings = settings
        if orchestrator is None:
            from sushi.domains.agents.system.agent.agent.agents.orchestrator.agent import (
                OrchestratorAgent,
            )

            orchestrator = OrchestratorAgent(settings)
        self._orchestrator = orchestrator
        self._instruction_loader = instruction_loader or InstructionLoader()
        self._conversations = conversations or InMemoryAgentConversationStore()
        self._history_limit = history_limit
        self._max_session_chars = max_session_chars

    async def execute(self, request: AgentChatRequest) -> AgentChatResult:
        """Run one chat turn through the underlying orchestrator shell."""
        session_id = _normalize_session_id(
            request.session_id,
            max_session_chars=self._max_session_chars,
        )
        correlation_id = (request.correlation_id or "").strip() or "correlation-missing"
        history = await self._conversations.load_recent(
            session_id,
            limit=self._history_limit,
        )
        prompt_message = _compose_turn_input(request.message, history)
        metadata = dict(request.metadata)
        metadata.setdefault("history_turns", len(history))

        response = await self._orchestrator.run(
            RunRequest(
                message=prompt_message,
                session_id=session_id,
                correlation_id=correlation_id,
                metadata=metadata,
            ),
            instructions=self._instruction_loader.load_orchestrator_instructions(),
        )

        if response.status == "completed" and response.output_text.strip():
            await self._conversations.append_exchange(
                session_id,
                user_message=request.message,
                assistant_message=response.output_text,
                run_id=response.run_id,
            )

        return AgentChatResult(
            status="ok" if response.status == "completed" else "error",
            run_id=response.run_id,
            session_id=response.session_id,
            correlation_id=response.correlation_id or correlation_id,
            output_text=response.output_text,
            assistant_name="sushi",
            summary=response.summary,
            model=_read_model_name(response.data),
            error_code=response.error_code,
            metadata={
                **dict(response.data),
                "history_turns": len(history),
            },
        )


def _read_model_name(data: dict[str, object]) -> str | None:
    model = data.get("model")
    return model if isinstance(model, str) and model.strip() else None


def _normalize_session_id(session_id: str, *, max_session_chars: int) -> str:
    normalized = session_id.strip() or "default_session"
    return normalized[:max_session_chars]


def _compose_turn_input(message: str, history) -> str:
    prior_history = render_history(history)
    if not prior_history:
        return message

    return (
        "Continue the existing conversation faithfully.\n\n"
        "Recent conversation:\n"
        f"{prior_history}\n\n"
        "Latest user message:\n"
        f"{message}"
    )
