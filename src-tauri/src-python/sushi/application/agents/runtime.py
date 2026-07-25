"""Application runtime boundary for Sushi's chat-first agent baseline."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from sushi.application.agents.contracts import AgentChatRequest, AgentChatResult
from sushi.application.agents.instruction_loader import InstructionLoader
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
    ) -> None:
        self._settings = settings
        if orchestrator is None:
            from sushi.domains.agents.system.agent.agent.agents.orchestrator.agent import (
                OrchestratorAgent,
            )

            orchestrator = OrchestratorAgent(settings)
        self._orchestrator = orchestrator
        self._instruction_loader = instruction_loader or InstructionLoader()

    async def execute(self, request: AgentChatRequest) -> AgentChatResult:
        """Run one chat turn through the underlying orchestrator shell."""
        session_id = request.session_id.strip() or "default_session"
        correlation_id = (request.correlation_id or "").strip() or "correlation-missing"

        response = await self._orchestrator.run(
            RunRequest(
                message=request.message,
                session_id=session_id,
                correlation_id=correlation_id,
                metadata=dict(request.metadata),
            ),
            instructions=self._instruction_loader.load_orchestrator_instructions(),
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
            metadata=dict(response.data),
        )


def _read_model_name(data: dict[str, object]) -> str | None:
    model = data.get("model")
    return model if isinstance(model, str) and model.strip() else None
