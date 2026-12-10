from __future__ import annotations

from functools import lru_cache

from agent_system.agent.agent.agents.orchestrator.agent import OrchestratorAgent
from agent_system.agent.agent.common.schemas import RunRequest, RunResponse
from agent_system.agent.agent.settings import get_settings


async def accept_orchestrator_run(request: RunRequest) -> RunResponse:
    """Execute one non-streaming request through the orchestrator shell."""
    return await _orchestrator().run(request)


@lru_cache(maxsize=1)
def _orchestrator() -> OrchestratorAgent:
    """Return the process-wide orchestrator shell."""
    return OrchestratorAgent(get_settings())
