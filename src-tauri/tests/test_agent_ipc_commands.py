from __future__ import annotations

import asyncio
import importlib
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock


class _StructLogger:
    def debug(self, *args, **kwargs):
        return None

    info = debug
    warning = debug
    error = debug


if "structlog" not in sys.modules:
    sys.modules["structlog"] = types.SimpleNamespace(
        get_logger=lambda *args, **kwargs: _StructLogger()
    )


class _Commands:
    def command(self):
        def decorator(fn):
            return fn

        return decorator


class _Manager:
    @staticmethod
    def state(app_handle, key):
        return app_handle._states[key]


class _Emitter:
    @staticmethod
    def emit(*args, **kwargs):
        return None


if "pytauri" not in sys.modules:
    sys.modules["pytauri"] = types.SimpleNamespace(
        AppHandle=object,
        Commands=_Commands,
        Emitter=_Emitter,
        Manager=_Manager,
    )


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src-tauri" / "src-python") not in sys.path:
    sys.path.insert(0, str(ROOT / "src-tauri" / "src-python"))


contracts = importlib.import_module("sushi.application.agents.contracts")
agent_service_module = importlib.import_module("sushi.agent_service")
agent_module = importlib.import_module("sushi.ipc.commands.agents")
models = importlib.import_module("sushi.models")


class _Handle:
    def __init__(self, states: dict[object, object]):
        self._states = states


class _EmitterRecorder:
    emitted: list[tuple[str, dict[str, object]]] = []

    @classmethod
    def reset(cls) -> None:
        cls.emitted = []

    @staticmethod
    def emit(_app_handle, event_name, payload):
        _EmitterRecorder.emitted.append(
            (
                event_name,
                payload.model_dump(by_alias=True, exclude_none=True),
            )
        )


class AgentIpcCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self._original_emitter = agent_module.Emitter
        agent_module.Emitter = _EmitterRecorder
        _EmitterRecorder.reset()

    def tearDown(self) -> None:
        agent_module.Emitter = self._original_emitter

    def test_request_serializes_in_camel_case(self) -> None:
        request = models.AgentChatRequestModel(
            message="Hello Sushi",
            session_id="session-1",
            correlation_id="corr-1",
            metadata={"source": "chat-panel"},
        )

        payload = request.model_dump(by_alias=True, exclude_none=True)

        self.assertEqual(
            {
                "message": "Hello Sushi",
                "sessionId": "session-1",
                "correlationId": "corr-1",
                "metadata": {"source": "chat-panel"},
            },
            payload,
        )

    def test_agent_chat_routes_through_agent_service(self) -> None:
        run = AsyncMock(
            return_value=contracts.AgentChatResult(
                status="ok",
                run_id="run-1",
                session_id="session-1",
                correlation_id="corr-1",
                output_text="Hello from Sushi",
                assistant_name="sushi",
                summary="Completed",
                model="gpt-4.1-mini",
                metadata={"history_turns": 2},
            )
        )
        service = SimpleNamespace(run=run)
        handle = _Handle({agent_service_module.AgentService: service})

        result = asyncio.run(
            agent_module.agent_chat(
                models.AgentChatRequestModel(
                    message="Hello Sushi",
                    session_id="session-1",
                    correlation_id="corr-1",
                    metadata={"source": "chat-panel"},
                ),
                handle,
            )
        )

        run.assert_awaited_once()
        request = run.await_args.args[0]
        self.assertEqual("Hello Sushi", request.message)
        self.assertEqual("session-1", request.session_id)
        self.assertEqual({"source": "chat-panel"}, request.metadata)

        payload = result.model_dump(by_alias=True, exclude_none=True)
        self.assertEqual("ok", payload["status"])
        self.assertEqual("Hello from Sushi", payload["outputText"])
        self.assertEqual("gpt-4.1-mini", payload["model"])

    def test_agent_chat_stream_emits_normalized_events_and_returns_terminal_result(
        self,
    ) -> None:
        events = [
            contracts.AgentStreamEvent(
                type="started",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                assistant_name="sushi",
                metadata={"model": "gpt-4.1-mini"},
            ),
            contracts.AgentStreamEvent(
                type="delta",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                assistant_name="sushi",
                text_delta="Hello ",
                metadata={"model": "gpt-4.1-mini"},
            ),
            contracts.AgentStreamEvent(
                type="delta",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                assistant_name="sushi",
                text_delta="world",
                metadata={"model": "gpt-4.1-mini"},
            ),
            contracts.AgentStreamEvent(
                type="completed",
                run_id="run-stream-1",
                session_id="session-1",
                correlation_id="corr-1",
                assistant_name="sushi",
                output_text="Hello world",
                model="gpt-4.1-mini",
                metadata={"history_turns": 0},
            ),
        ]

        async def stream(_request):
            for event in events:
                yield event

        service = SimpleNamespace(stream=stream)
        handle = _Handle({agent_service_module.AgentService: service})

        result = asyncio.run(
            agent_module.agent_chat_stream(
                models.AgentChatRequestModel(
                    message="Hello Sushi",
                    session_id="session-1",
                    correlation_id="corr-1",
                ),
                handle,
            )
        )

        self.assertEqual(
            [
                "started",
                "delta",
                "delta",
                "completed",
            ],
            [payload["type"] for _, payload in _EmitterRecorder.emitted],
        )
        self.assertEqual("Hello ", _EmitterRecorder.emitted[1][1]["textDelta"])
        self.assertEqual("Hello world", result.output_text)
        self.assertEqual("gpt-4.1-mini", result.model)

    def test_agent_chat_returns_typed_error_when_service_state_is_missing(self) -> None:
        result = asyncio.run(
            agent_module.agent_chat(
                models.AgentChatRequestModel(message="Hello", session_id="session-1"),
                _Handle({}),
            )
        )

        payload = result.model_dump(by_alias=True, exclude_none=True)
        self.assertEqual("error", payload["status"])
        self.assertEqual("agent_unavailable", payload["errorCode"])
        self.assertEqual("session-1", payload["sessionId"])


if __name__ == "__main__":
    unittest.main()
