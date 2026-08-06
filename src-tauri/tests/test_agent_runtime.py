from __future__ import annotations

from collections.abc import AsyncIterator
import unittest
import tempfile
from pathlib import Path

from pydantic import SecretStr

from sushi.application.agents.contracts import AgentChatRequest
from sushi.application.agents.instruction_loader import (
    DEFAULT_ORCHESTRATOR_INSTRUCTIONS,
    InstructionLoader,
)
from sushi.application.agents.runtime import AgentRuntime
from sushi.application.agents.sessions import (
    FileBackedAgentConversationStore,
    InMemoryAgentConversationStore,
)
from sushi.domains.agents.system.agent.agent.common.schemas import RunResponse, RunStreamEvent
from sushi.domains.agents.system.agent.agent.settings import OpenAISettings, Settings


class _StubInstructionLoader:
    def __init__(self, instructions: str) -> None:
        self._instructions = instructions

    def load_orchestrator_instructions(self) -> str:
        return self._instructions


class _StubOrchestrator:
    def __init__(self, response: RunResponse) -> None:
        self.response = response
        self.calls: list[tuple[object, str | None]] = []
        self.stream_calls: list[tuple[object, str | None]] = []
        self.stream_events: list[RunStreamEvent] = []

    async def run(self, request, *, instructions: str | None = None) -> RunResponse:
        self.calls.append((request, instructions))
        return self.response

    async def run_streamed(
        self,
        request,
        *,
        instructions: str | None = None,
    ) -> AsyncIterator[RunStreamEvent]:
        self.stream_calls.append((request, instructions))
        for event in self.stream_events:
            yield event


def _configured_settings() -> Settings:
    return Settings(
        openai=OpenAISettings(api_key=SecretStr("test-key"), model="test-model")
    )


class AgentInstructionLoaderTests(unittest.TestCase):
    def test_loader_reads_packaged_orchestrator_instructions(self) -> None:
        instructions = InstructionLoader().load_orchestrator_instructions()

        self.assertIn("You are Sushi", instructions)
        self.assertIn("Sushi Notes app", instructions)

    def test_default_fallback_is_non_empty(self) -> None:
        self.assertTrue(DEFAULT_ORCHESTRATOR_INSTRUCTIONS)


class AgentRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_file_backed_store_persists_turns_across_instances(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            first = FileBackedAgentConversationStore(Path(temp_dir))
            await first.append_exchange(
                "session-persisted",
                user_message="Hello",
                assistant_message="Hi there",
                run_id="run-1",
            )

            second = FileBackedAgentConversationStore(Path(temp_dir))
            persisted = await second.load_recent("session-persisted", limit=10)

        self.assertEqual(
            [("user", "Hello"), ("assistant", "Hi there")],
            [(turn.role, turn.content) for turn in persisted],
        )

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
            _configured_settings(),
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
        self.assertEqual({"source": "test", "history_turns": 0}, request.metadata)
        self.assertEqual("Test instructions", instructions)

    async def test_runtime_maps_failures_without_throwing(self) -> None:
        runtime = AgentRuntime(
            _configured_settings(),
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

    async def test_runtime_returns_degraded_error_when_agent_key_is_missing(self) -> None:
        runtime = AgentRuntime(
            Settings(),
            orchestrator=_StubOrchestrator(
                RunResponse(
                    run_id="unused",
                    session_id="unused",
                    correlation_id="unused",
                    status="completed",
                    output_text="unused",
                    data={},
                )
            ),
            instruction_loader=_StubInstructionLoader("Test instructions"),
        )

        result = await runtime.execute(
            AgentChatRequest(
                message="Hello",
                session_id="session-1",
                correlation_id="corr-1",
            )
        )

        self.assertEqual("error", result.status)
        self.assertEqual("agent_api_key_missing", result.error_code)
        self.assertTrue(result.metadata["degraded_mode"])

    async def test_runtime_stream_returns_degraded_error_when_agent_key_is_missing(
        self,
    ) -> None:
        runtime = AgentRuntime(
            Settings(),
            orchestrator=_StubOrchestrator(
                RunResponse(
                    run_id="unused",
                    session_id="unused",
                    correlation_id="unused",
                    status="completed",
                    output_text="unused",
                    data={},
                )
            ),
            instruction_loader=_StubInstructionLoader("Test instructions"),
        )

        events = [
            event
            async for event in runtime.execute_stream(
                AgentChatRequest(
                    message="Hello",
                    session_id="session-1",
                    correlation_id="corr-1",
                )
            )
        ]

        self.assertEqual(["error"], [event.type for event in events])
        self.assertEqual("agent_api_key_missing", events[0].error_code)

    async def test_runtime_replays_recent_history_and_persists_exchange(self) -> None:
        orchestrator = _StubOrchestrator(
            RunResponse(
                run_id="run-2",
                session_id="session-1",
                correlation_id="corr-2",
                status="completed",
                output_text="Second answer",
                summary="Completed",
                data={"model": "gemini-2.5-flash"},
            )
        )
        conversations = InMemoryAgentConversationStore()
        await conversations.append_exchange(
            "session-1",
            user_message="First question",
            assistant_message="First answer",
            run_id="run-1",
        )
        runtime = AgentRuntime(
            _configured_settings(),
            orchestrator=orchestrator,
            instruction_loader=_StubInstructionLoader("Test instructions"),
            conversations=conversations,
        )

        result = await runtime.execute(
            AgentChatRequest(
                message="Second question",
                session_id="session-1",
                correlation_id="corr-2",
            )
        )

        request, _instructions = orchestrator.calls[0]
        self.assertIn("Recent conversation:", request.message)
        self.assertIn("User: First question", request.message)
        self.assertIn("Assistant: First answer", request.message)
        self.assertIn("Latest user message:\nSecond question", request.message)
        self.assertEqual(2, result.metadata["history_turns"])

        persisted = await conversations.load_recent("session-1", limit=10)
        self.assertEqual(
            [
                ("user", "First question"),
                ("assistant", "First answer"),
                ("user", "Second question"),
                ("assistant", "Second answer"),
            ],
            [(turn.role, turn.content) for turn in persisted],
        )

    async def test_runtime_keeps_sessions_isolated(self) -> None:
        conversations = InMemoryAgentConversationStore()
        await conversations.append_exchange(
            "session-a",
            user_message="Alpha question",
            assistant_message="Alpha answer",
            run_id="run-a",
        )
        runtime = AgentRuntime(
            _configured_settings(),
            orchestrator=_StubOrchestrator(
                RunResponse(
                    run_id="run-b",
                    session_id="session-b",
                    correlation_id="corr-b",
                    status="completed",
                    output_text="Beta answer",
                    summary="Completed",
                    data={},
                )
            ),
            instruction_loader=_StubInstructionLoader("Test instructions"),
            conversations=conversations,
        )

        await runtime.execute(
            AgentChatRequest(
                message="Beta question",
                session_id="session-b",
                correlation_id="corr-b",
            )
        )

        session_a = await conversations.load_recent("session-a", limit=10)
        session_b = await conversations.load_recent("session-b", limit=10)
        self.assertEqual(
            [("user", "Alpha question"), ("assistant", "Alpha answer")],
            [(turn.role, turn.content) for turn in session_a],
        )
        self.assertEqual(
            [("user", "Beta question"), ("assistant", "Beta answer")],
            [(turn.role, turn.content) for turn in session_b],
        )

    async def test_runtime_streams_deltas_and_persists_completed_exchange(self) -> None:
        orchestrator = _StubOrchestrator(
            RunResponse(
                run_id="unused",
                session_id="unused",
                correlation_id="unused",
                status="completed",
                output_text="unused",
                data={},
            )
        )
        orchestrator.stream_events = [
            RunStreamEvent(
                type="started",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                data={"model": "gpt-4.1-mini"},
            ),
            RunStreamEvent(
                type="output_text_delta",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                text_delta="Hello ",
                data={"model": "gpt-4.1-mini"},
            ),
            RunStreamEvent(
                type="output_text_delta",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                text_delta="world",
                data={"model": "gpt-4.1-mini"},
            ),
            RunStreamEvent(
                type="completed",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                output_text="Hello world",
                data={"model": "gpt-4.1-mini"},
            ),
        ]
        conversations = InMemoryAgentConversationStore()
        runtime = AgentRuntime(
            _configured_settings(),
            orchestrator=orchestrator,
            instruction_loader=_StubInstructionLoader("Test instructions"),
            conversations=conversations,
        )

        events = [
            event
            async for event in runtime.execute_stream(
                AgentChatRequest(
                    message="Say hello",
                    session_id="session-1",
                    correlation_id="corr-1",
                )
            )
        ]

        self.assertEqual(
            ["started", "delta", "delta", "completed"],
            [event.type for event in events],
        )
        self.assertEqual("Hello ", events[1].text_delta)
        self.assertEqual("Hello world", events[-1].output_text)
        self.assertEqual("gpt-4.1-mini", events[-1].model)
        stream_request, instructions = orchestrator.stream_calls[0]
        self.assertEqual("Say hello", stream_request.message)
        self.assertEqual({"history_turns": 0}, stream_request.metadata)
        self.assertEqual("Test instructions", instructions)

        persisted = await conversations.load_recent("session-1", limit=10)
        self.assertEqual(
            [("user", "Say hello"), ("assistant", "Hello world")],
            [(turn.role, turn.content) for turn in persisted],
        )

    async def test_runtime_stream_failure_does_not_persist_exchange(self) -> None:
        orchestrator = _StubOrchestrator(
            RunResponse(
                run_id="unused",
                session_id="unused",
                correlation_id="unused",
                status="completed",
                output_text="unused",
                data={},
            )
        )
        orchestrator.stream_events = [
            RunStreamEvent(
                type="started",
                run_id="run-stream-err",
                session_id="session-err",
                correlation_id="corr-err",
                data={},
            ),
            RunStreamEvent(
                type="failed",
                run_id="run-stream-err",
                session_id="session-err",
                correlation_id="corr-err",
                output_text="**Run failed:** unavailable",
                error_code="backend_unavailable",
                data={},
            ),
        ]
        conversations = InMemoryAgentConversationStore()
        runtime = AgentRuntime(
            _configured_settings(),
            orchestrator=orchestrator,
            instruction_loader=_StubInstructionLoader("Test instructions"),
            conversations=conversations,
        )

        events = [
            event
            async for event in runtime.execute_stream(
                AgentChatRequest(
                    message="Fail please",
                    session_id="session-err",
                    correlation_id="corr-err",
                )
            )
        ]

        self.assertEqual(["started", "error"], [event.type for event in events])
        self.assertEqual("backend_unavailable", events[-1].error_code)
        persisted = await conversations.load_recent("session-err", limit=10)
        self.assertEqual((), persisted)


if __name__ == "__main__":
    unittest.main()
