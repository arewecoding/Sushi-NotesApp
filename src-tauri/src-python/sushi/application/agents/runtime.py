"""Application runtime boundary for Sushi's chat-first agent baseline."""

from __future__ import annotations

from collections.abc import AsyncIterator
import logging
from typing import TYPE_CHECKING, Protocol

from sushi.application.agents.contracts import (
    AgentChatRequest,
    AgentChatResult,
    AgentStreamEvent,
)
from sushi.application.agents.instruction_loader import InstructionLoader
from sushi.application.agents.sessions import (
    AgentConversationStore,
    InMemoryAgentConversationStore,
    render_history,
)
from sushi.domains.agents.system.agent.agent.common.schemas import (
    RunRequest,
    RunStreamEvent,
)
from sushi.domains.agents.system.agent.agent.settings import Settings

if TYPE_CHECKING:
    from sushi.domains.agents.system.agent.agent.agents.orchestrator.agent import (
        OrchestratorAgent,
    )

log = logging.getLogger(__name__)


class OrchestratorRunner(Protocol):
    async def run(
        self,
        request: RunRequest,
        *,
        instructions: str | None = None,
    ): ...

    def run_streamed(
        self,
        request: RunRequest,
        *,
        instructions: str | None = None,
    ) -> AsyncIterator[RunStreamEvent]: ...


class AgentRuntime:
    """Own the app-facing contract for a single assistant chat runtime."""

    def __init__(
        self,
        settings: Settings,
        *,
        orchestrator: OrchestratorRunner | None = None,
        instruction_loader: InstructionLoader | None = None,
        conversations: AgentConversationStore | None = None,
        startup_error: str | None = None,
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
        self._startup_error = startup_error
        self._history_limit = history_limit
        self._max_session_chars = max_session_chars

    async def execute(self, request: AgentChatRequest) -> AgentChatResult:
        """Run one chat turn through the underlying orchestrator shell."""
        prepared = await self._prepare_request(request)
        config_error = self._configuration_error(prepared)
        if config_error is not None:
            return config_error

        logger = logging.LoggerAdapter(
            log,
            {
                "session_id": prepared.session_id,
                "correlation_id": prepared.correlation_id,
            },
        )
        logger.info(
            "agent_runtime_execute_started history_turns=%s",
            prepared.history_turns,
        )

        response = await self._orchestrator.run(
            RunRequest(
                message=prepared.prompt_message,
                session_id=prepared.session_id,
                correlation_id=prepared.correlation_id,
                metadata=prepared.metadata,
            ),
            instructions=self._instruction_loader.load_orchestrator_instructions(),
        )

        if response.status == "completed" and response.output_text.strip():
            await self._conversations.append_exchange(
                prepared.session_id,
                user_message=request.message,
                assistant_message=response.output_text,
                run_id=response.run_id,
            )

        result = AgentChatResult(
            status="ok" if response.status == "completed" else "error",
            run_id=response.run_id,
            session_id=response.session_id,
            correlation_id=response.correlation_id or prepared.correlation_id,
            output_text=response.output_text,
            assistant_name="sushi",
            summary=response.summary,
            model=_read_model_name(response.data),
            error_code=response.error_code,
            metadata={
                **dict(response.data),
                "history_turns": prepared.history_turns,
            },
        )
        logger.info(
            "agent_runtime_execute_finished run_id=%s status=%s error_code=%s",
            result.run_id,
            result.status,
            result.error_code,
        )
        return result

    async def execute_stream(
        self,
        request: AgentChatRequest,
    ) -> AsyncIterator[AgentStreamEvent]:
        """Run one chat turn and emit normalized stream events."""
        prepared = await self._prepare_request(request)
        config_error = self._configuration_error(prepared)
        if config_error is not None:
            yield _result_to_stream_event(config_error)
            return

        logger = logging.LoggerAdapter(
            log,
            {
                "session_id": prepared.session_id,
                "correlation_id": prepared.correlation_id,
            },
        )
        logger.info(
            "agent_runtime_stream_started history_turns=%s",
            prepared.history_turns,
        )
        started_emitted = False
        terminal_event: AgentStreamEvent | None = None

        async for event in self._orchestrator.run_streamed(
            RunRequest(
                message=prepared.prompt_message,
                session_id=prepared.session_id,
                correlation_id=prepared.correlation_id,
                metadata=prepared.metadata,
            ),
            instructions=self._instruction_loader.load_orchestrator_instructions(),
        ):
            normalized = _map_stream_event(
                event,
                fallback_correlation_id=prepared.correlation_id,
                history_turns=prepared.history_turns,
            )
            if normalized.type == "started":
                started_emitted = True
            elif normalized.type == "completed":
                terminal_event = normalized
                if normalized.output_text.strip():
                    await self._conversations.append_exchange(
                        prepared.session_id,
                        user_message=request.message,
                        assistant_message=normalized.output_text,
                        run_id=normalized.run_id,
                    )
            elif normalized.type == "error":
                terminal_event = normalized
            yield normalized

        if not started_emitted:
            yield AgentStreamEvent(
                type="started",
                run_id="orch_run_missing",
                session_id=prepared.session_id,
                correlation_id=prepared.correlation_id,
                assistant_name="sushi",
                metadata={"history_turns": prepared.history_turns},
            )

        if terminal_event is None:
            yield AgentStreamEvent(
                type="error",
                run_id="orch_run_incomplete",
                session_id=prepared.session_id,
                correlation_id=prepared.correlation_id,
                assistant_name="sushi",
                error_code="stream_incomplete",
                metadata={"history_turns": prepared.history_turns},
            )
            logger.warning(
                "agent_runtime_stream_incomplete run_id=%s",
                "orch_run_incomplete",
            )
            return

        logger.info(
            "agent_runtime_stream_finished run_id=%s event_type=%s error_code=%s",
            terminal_event.run_id,
            terminal_event.type,
            terminal_event.error_code,
        )

    async def _prepare_request(self, request: AgentChatRequest) -> "_PreparedRunRequest":
        session_id = _normalize_session_id(
            request.session_id,
            max_session_chars=self._max_session_chars,
        )
        correlation_id = (request.correlation_id or "").strip() or "correlation-missing"
        history = await self._conversations.load_recent(
            session_id,
            limit=self._history_limit,
        )
        metadata = dict(request.metadata)
        metadata.setdefault("history_turns", len(history))
        return _PreparedRunRequest(
            session_id=session_id,
            correlation_id=correlation_id,
            prompt_message=_compose_turn_input(request.message, history),
            metadata=metadata,
            history_turns=len(history),
        )

    def _configuration_error(
        self,
        prepared: "_PreparedRunRequest",
    ) -> AgentChatResult | None:
        if self._startup_error:
            return AgentChatResult(
                status="error",
                run_id="agent-config-invalid",
                session_id=prepared.session_id,
                correlation_id=prepared.correlation_id,
                output_text=(
                    "The local agent configuration is invalid. Fix the saved "
                    "AI settings and restart Sushi."
                ),
                assistant_name="sushi",
                error_code="agent_config_invalid",
                metadata={
                    "history_turns": prepared.history_turns,
                    "degraded_mode": True,
                },
            )

        missing_code = self._settings.openai.missing_configuration_code()
        if missing_code is None:
            return None

        return AgentChatResult(
            status="error",
            run_id="agent-config-missing",
            session_id=prepared.session_id,
            correlation_id=prepared.correlation_id,
            output_text=(
                "The local agent is not configured yet. Add your AI provider "
                "key in Settings and try again."
            ),
            assistant_name="sushi",
            error_code=missing_code,
            metadata={
                "history_turns": prepared.history_turns,
                "degraded_mode": True,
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


class _PreparedRunRequest:
    def __init__(
        self,
        *,
        session_id: str,
        correlation_id: str,
        prompt_message: str,
        metadata: dict[str, object],
        history_turns: int,
    ) -> None:
        self.session_id = session_id
        self.correlation_id = correlation_id
        self.prompt_message = prompt_message
        self.metadata = metadata
        self.history_turns = history_turns


def _map_stream_event(
    event: RunStreamEvent,
    *,
    fallback_correlation_id: str,
    history_turns: int,
) -> AgentStreamEvent:
    event_type = {
        "started": "started",
        "output_text_delta": "delta",
        "completed": "completed",
        "failed": "error",
    }[event.type]
    return AgentStreamEvent(
        type=event_type,
        run_id=event.run_id,
        session_id=event.session_id,
        correlation_id=event.correlation_id or fallback_correlation_id,
        assistant_name="sushi",
        text_delta=event.text_delta,
        output_text=event.output_text,
        model=_read_model_name(event.data),
        error_code=event.error_code,
        metadata={
            **dict(event.data),
            "history_turns": history_turns,
        },
    )


def _result_to_stream_event(result: AgentChatResult) -> AgentStreamEvent:
    return AgentStreamEvent(
        type="error",
        run_id=result.run_id,
        session_id=result.session_id,
        correlation_id=result.correlation_id,
        assistant_name=result.assistant_name,
        output_text=result.output_text,
        model=result.model,
        error_code=result.error_code,
        metadata=result.metadata,
    )
