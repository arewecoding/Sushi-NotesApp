"""
Sushi Agent Service
===================
Wraps the OpenAI Agents SDK orchestrator.
"""
from collections.abc import AsyncIterator

import structlog

from sushi.application.agents.contracts import (
    AgentChatRequest,
    AgentChatResult,
    AgentStreamEvent,
)
from sushi.application.agents.runtime import AgentRuntime
from sushi.domains.agents.system.agent.agent.settings import Settings

log = structlog.get_logger(__name__)


class AgentService:
    """
    Lifecycle wrapper around the OpenAI Agents SDK Orchestrator.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._runtime = AgentRuntime(self._settings)

    def start(self) -> None:
        """Initialize any background tasks if necessary."""
        log.info("agent_service_started")

    async def run(self, request: AgentChatRequest) -> AgentChatResult:
        """Execute one application-level agent chat request."""
        return await self._runtime.execute(request)

    async def stream(self, request: AgentChatRequest) -> AsyncIterator[AgentStreamEvent]:
        """Stream one application-level agent chat request."""
        async for event in self._runtime.execute_stream(request):
            yield event

    async def query(self, message: str, session_id: str) -> str:
        """
        Send a query to the orchestrator agent and get the response text.
        """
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
