"""Application-level lifecycle wrapper for the chat-first agent runtime."""

from __future__ import annotations

from collections.abc import AsyncIterator

import structlog

from sushi.application.agents.contracts import (
    AgentChatRequest,
    AgentChatResult,
    AgentStreamEvent,
)
from sushi.application.agents.runtime import AgentRuntime
from sushi.application.agents.sessions import AgentConversationStore
from sushi.domains.agents.system.agent.agent.settings import Settings

log = structlog.get_logger(__name__)


class AgentService:
    """Lifecycle wrapper around the application-facing agent runtime."""

    def __init__(
        self,
        settings: Settings,
        *,
        conversations: AgentConversationStore | None = None,
        startup_error: str | None = None,
    ) -> None:
        self._settings = settings
        self._startup_error = startup_error
        self._runtime = AgentRuntime(
            self._settings,
            conversations=conversations,
            startup_error=startup_error,
        )

    def start(self) -> None:
        """Initialize any background tasks if necessary."""
        log.info(
            "agent_service_started",
            configured=self._settings.openai.missing_configuration_code() is None,
            startup_error=self._startup_error,
        )

    async def run(self, request: AgentChatRequest) -> AgentChatResult:
        """Execute one application-level agent chat request."""
        logger = log.bind(
            session_id=request.session_id,
            correlation_id=request.correlation_id,
        )
        logger.info("agent_service_run_started")
        result = await self._runtime.execute(request)
        logger.info(
            "agent_service_run_finished",
            run_id=result.run_id,
            status=result.status,
            error_code=result.error_code,
        )
        return result

    async def stream(self, request: AgentChatRequest) -> AsyncIterator[AgentStreamEvent]:
        """Stream one application-level agent chat request."""
        logger = log.bind(
            session_id=request.session_id,
            correlation_id=request.correlation_id,
        )
        logger.info("agent_service_stream_started")
        async for event in self._runtime.execute_stream(request):
            if event.type in {"completed", "error"}:
                logger.info(
                    "agent_service_stream_terminal",
                    run_id=event.run_id,
                    event_type=event.type,
                    error_code=event.error_code,
                )
            yield event

    async def query(self, message: str, session_id: str) -> str:
        """Compatibility shim that returns only the assistant text output."""
        log.info("agent_query_started", session_id=session_id)

        response = await self.run(
            AgentChatRequest(
                session_id=session_id,
                message=message,
            )
        )

        if response.status == "error":
            log.error(
                "agent_query_failed",
                session_id=session_id,
                error=response.output_text,
                error_code=response.error_code,
            )
            raise RuntimeError(response.output_text)

        log.info("agent_query_completed", session_id=session_id)
        return response.output_text
