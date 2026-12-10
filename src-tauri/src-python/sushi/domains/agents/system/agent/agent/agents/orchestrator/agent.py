from __future__ import annotations

from collections.abc import AsyncIterator
import logging
from dataclasses import dataclass
from uuid import uuid4

from agents import Agent, Runner, AsyncOpenAI, OpenAIChatCompletionsModel, set_tracing_disabled
from agents.stream_events import RawResponsesStreamEvent

from sushi.domains.agents.system.agent.agent.common.schemas import (
    RunRequest,
    RunResponse,
    RunStreamEvent,
)
from sushi.domains.agents.system.agent.agent.llm.factory import LLMRuntimeFactory
from sushi.domains.agents.system.agent.agent.settings import Settings

set_tracing_disabled(disabled=True)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrchestratorRunResult:
    """Result of one non-streaming orchestrator run."""
    response: RunResponse


class OrchestratorAgent:
    """Base Orchestrator Agent powered by OpenAI Agents SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._llm = LLMRuntimeFactory(settings)
        self._llm.configure_sdk_defaults()

    def _build_agent(self, instructions: str) -> Agent:
        """Construct the core SDK agent with base instructions."""
        api_key = self._settings.openai.api_key.get_secret_value() if self._settings.openai.api_key else None
        client = AsyncOpenAI(api_key=api_key, base_url=self._settings.openai.base_url)
        model_name = self._llm.model_name("orchestrator")
        model = OpenAIChatCompletionsModel(model=model_name, openai_client=client)

        return Agent(
            name="Orchestrator",
            instructions=instructions,
            tools=[],  # Setup tools later
            handoffs=[], # Setup handoffs later
            model=model
        )

    async def run(
        self,
        request: RunRequest,
        *,
        instructions: str | None = None,
    ) -> RunResponse:
        """Run one request through the orchestrator synchronously (blocking)."""

        try:
            agent = self._build_agent(
                instructions=instructions
                or "You are Sushi, a helpful chat assistant for the Sushi Notes app."
            )
            model_name = self._llm.model_name("orchestrator")

            # Using non-streaming runner for base setup
            result = await Runner.run(
                agent,
                input=request.message,
                max_turns=self._settings.openai.max_turns
            )

            final_output = result.final_output
            final_text = final_output if isinstance(final_output, str) else str(final_output)

            return RunResponse(
                run_id="orch_run_" + uuid4().hex[:12],
                session_id=request.session_id,
                correlation_id=request.correlation_id,
                status="completed",
                output_text=final_text,
                summary="Completed by orchestrator.",
                data={"model": model_name},
            )

        except Exception as e:
            logger.exception("Orchestrator run failed")
            return RunResponse(
                run_id="orch_run_err",
                session_id=request.session_id,
                correlation_id=request.correlation_id,
                status="failed",
                output_text=f"**Run failed:** {str(e)}",
                error_code="backend_unavailable",
                data={"model": self._llm.model_name("orchestrator")},
            )

    async def run_streamed(
        self,
        request: RunRequest,
        *,
        instructions: str | None = None,
    ) -> AsyncIterator[RunStreamEvent]:
        """Run one request through the orchestrator with streamed text deltas."""

        model_name = self._llm.model_name("orchestrator")
        run_id = "orch_run_" + uuid4().hex[:12]
        yield RunStreamEvent(
            type="started",
            run_id=run_id,
            session_id=request.session_id,
            correlation_id=request.correlation_id,
            data={"model": model_name},
        )

        try:
            agent = self._build_agent(
                instructions=instructions
                or "You are Sushi, a helpful chat assistant for the Sushi Notes app."
            )
            result = Runner.run_streamed(
                agent,
                input=request.message,
                max_turns=self._settings.openai.max_turns,
            )

            deltas: list[str] = []
            async for event in result.stream_events():
                if not isinstance(event, RawResponsesStreamEvent):
                    continue
                delta = _extract_text_delta(event.data)
                if not delta:
                    continue
                deltas.append(delta)
                yield RunStreamEvent(
                    type="output_text_delta",
                    run_id=run_id,
                    session_id=request.session_id,
                    correlation_id=request.correlation_id,
                    text_delta=delta,
                    data={"model": model_name},
                )

            final_output = result.final_output
            if final_output is None:
                final_text = "".join(deltas)
            else:
                final_text = (
                    final_output if isinstance(final_output, str) else str(final_output)
                )
            yield RunStreamEvent(
                type="completed",
                run_id=run_id,
                session_id=request.session_id,
                correlation_id=request.correlation_id,
                output_text=final_text,
                data={"model": model_name},
            )
        except Exception as exc:
            logger.exception("Orchestrator stream failed")
            yield RunStreamEvent(
                type="failed",
                run_id=run_id,
                session_id=request.session_id,
                correlation_id=request.correlation_id,
                output_text=f"**Run failed:** {str(exc)}",
                error_code="backend_unavailable",
                data={"model": model_name},
            )


def _extract_text_delta(event_data: object) -> str:
    event_type = getattr(event_data, "type", None)
    if event_type != "response.output_text.delta":
        return ""

    delta = getattr(event_data, "delta", "")
    return delta if isinstance(delta, str) else ""
