from __future__ import annotations

import unittest

from sushi.application.agents.contracts import AgentChatRequest
from sushi.application.agents.instruction_loader import (
    DEFAULT_ORCHESTRATOR_INSTRUCTIONS,
    InstructionLoader,
)
from sushi.application.agents.runtime import AgentRuntime
from sushi.domains.agents.system.agent.agent.common.schemas import RunResponse
from sushi.domains.agents.system.agent.agent.settings import Settings


class _StubInstructionLoader:
    def __init__(self, instructions: str) -> None:
        self._instructions = instructions

    def load_orchestrator_instructions(self) -> str:
        return self._instructions


class _StubOrchestrator:
    def __init__(self, response: RunResponse) -> None:
        self.response = response
        self.calls: list[tuple[object, str | None]] = []

    async def run(self, request, *, instructions: str | None = None) -> RunResponse:
        self.calls.append((request, instructions))
        return self.response


class AgentInstructionLoaderTests(unittest.TestCase):
    def test_loader_reads_packaged_orchestrator_instructions(self) -> None:
        instructions = InstructionLoader().load_orchestrator_instructions()

        self.assertIn("You are Sushi", instructions)
        self.assertIn("Sushi Notes app", instructions)

    def test_default_fallback_is_non_empty(self) -> None:
        self.assertTrue(DEFAULT_ORCHESTRATOR_INSTRUCTIONS)


class AgentRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_runtime_normalizes_request_and_maps_success(self) -> None:
        orchestrator = _StubOrchestrator(
            RunResponse(
                run_id="run-1",
                session_id="session-1",
                correlation_id="corr-1",
                status="completed",
                output_text="Hello from Sushi",
                summary="Completed",
                data={"model": "gemini-2.5-flash"},
            )
        )
        runtime = AgentRuntime(
            Settings(),
            orchestrator=orchestrator,
            instruction_loader=_StubInstructionLoader("Test instructions"),
        )

        result = await runtime.execute(
            AgentChatRequest(
                message="Hello",
                session_id="  session-1  ",
                correlation_id="  corr-1  ",
                metadata={"source": "test"},
            )
        )

        self.assertEqual("ok", result.status)
        self.assertEqual("session-1", result.session_id)
        self.assertEqual("corr-1", result.correlation_id)
        self.assertEqual("Hello from Sushi", result.output_text)
        self.assertEqual("gemini-2.5-flash", result.model)
        self.assertEqual("sushi", result.assistant_name)
        request, instructions = orchestrator.calls[0]
        self.assertEqual("session-1", request.session_id)
        self.assertEqual("corr-1", request.correlation_id)
        self.assertEqual({"source": "test"}, request.metadata)
        self.assertEqual("Test instructions", instructions)

    async def test_runtime_maps_failures_without_throwing(self) -> None:
        runtime = AgentRuntime(
            Settings(),
            orchestrator=_StubOrchestrator(
                RunResponse(
                    run_id="run-err",
                    session_id="default_session",
                    correlation_id=None,
                    status="failed",
                    output_text="**Run failed:** unavailable",
                    error_code="backend_unavailable",
                    data={},
                )
            ),
            instruction_loader=_StubInstructionLoader("Test instructions"),
        )

        result = await runtime.execute(
            AgentChatRequest(
                message="Hello",
                session_id=" ",
                correlation_id=None,
            )
        )

        self.assertEqual("error", result.status)
        self.assertEqual("default_session", result.session_id)
        self.assertEqual("correlation-missing", result.correlation_id)
        self.assertEqual("backend_unavailable", result.error_code)


if __name__ == "__main__":
    unittest.main()
