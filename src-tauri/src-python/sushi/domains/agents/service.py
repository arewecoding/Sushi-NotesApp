"""
Sushi Agent Service
===================
Wraps the OpenAI Agents SDK orchestrator.
"""
import structlog
from typing import Optional

from pytauri import AppHandle

from sushi.domains.agents.system.agent.agent.settings import Settings
from sushi.domains.agents.system.agent.agent.agents.orchestrator.agent import OrchestratorAgent
from sushi.domains.agents.system.agent.agent.common.schemas import RunRequest

log = structlog.get_logger(__name__)


class AgentService:
    """
    Lifecycle wrapper around the OpenAI Agents SDK Orchestrator.
    """

    def __init__(self, app_handle: AppHandle) -> None:
        self.app_handle = app_handle
        self._settings = Settings()
        self._orchestrator = OrchestratorAgent(self._settings)

    def start(self) -> None:
        """Initialize any background tasks if necessary."""
        log.info("agent_service_started")

    async def query(self, message: str, session_id: str) -> str:
        """
        Send a query to the orchestrator agent and get the response text.
        """
        log.info("agent_query_started", session_id=session_id)

        request = RunRequest(
            session_id=session_id,
            message=message,
        )

        response = await self._orchestrator.run(request)

        if response.status == "failed":
            log.error("agent_query_failed", session_id=session_id, error=response.output_text)
            raise Exception(response.output_text)

        log.info("agent_query_completed", session_id=session_id)
        return response.output_text
