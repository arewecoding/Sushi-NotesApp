from __future__ import annotations

import asyncio
import importlib
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock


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


contracts = importlib.import_module("sushi.application.chat.contracts")
knowledge_models = importlib.import_module("sushi.domains.knowledge.models")
vault_index = importlib.import_module("sushi.domains.vault.index")
runtime_module = importlib.import_module("sushi.application.chat.runtime_service")
models = importlib.import_module("sushi.models")
rag_module = importlib.import_module("sushi.ipc.commands.rag")
search_module = importlib.import_module("sushi.ipc.commands.search")


class _Handle:
    def __init__(self, states: dict[object, object]):
        self._states = states


class GroundedIpcCommandTests(unittest.TestCase):
    def test_rag_query_request_serializes_scope_and_note_id_in_camel_case(self) -> None:
        request = models.RagQueryRequest(
            query="question",
            session_id="session-1",
            scope="note",
            note_id="note-1",
            correlation_id="corr-1",
        )

        payload = request.model_dump(by_alias=True, exclude_none=True)

        self.assertEqual(
            {
                "query": "question",
                "sessionId": "session-1",
                "scope": "note",
                "noteId": "note-1",
                "correlationId": "corr-1",
            },
            payload,
        )

    def test_rag_query_routes_through_grounded_chat_and_serializes_ms_latency(self) -> None:
        execute = AsyncMock(
            return_value=contracts.ChatSuccess(
                status="ok",
                run_id="run-1",
                session_id="session-1",
                correlation_id="corr-1",
                answer="Grounded answer",
                grounded=True,
                strategy="fts5",
                query_original="question",
                query_optimized="question",
                citations=(
                    contracts.Citation(
                        index=1,
                        note_id="note-1",
                        block_id="block-1",
                        note_title="Alpha note",
                        excerpt="Useful evidence",
                        relevance_score=0.9,
                    ),
                ),
                retrieval=contracts.RetrievalStats(
                    blocks_retrieved=3,
                    blocks_reranked=0,
                    blocks_in_context=1,
                    context_truncated=False,
                ),
                model="gemini-test",
                usage=contracts.TokenUsage(10, 5, 15),
                latency={"retrieval": 0.025, "total": 0.150},
            )
        )
        runtime = SimpleNamespace(chat=SimpleNamespace(execute=execute))
        handle = _Handle({runtime_module.KnowledgeRuntimeService: runtime})

        result = asyncio.run(
            rag_module.rag_query(
                models.RagQueryRequest(
                    query="question",
                    session_id="session-1",
                    scope="note",
                    note_id="note-1",
                    correlation_id="corr-1",
                ),
                handle,
            )
        )

        execute.assert_awaited_once()
        command = execute.await_args.args[0]
        self.assertEqual("note", command.scope)
        self.assertEqual("note-1", command.note_id)

        payload = result.model_dump(by_alias=True, exclude_none=True)
        self.assertEqual("ok", payload["status"])
        self.assertEqual("run-1", payload["runId"])
        self.assertEqual("session-1", payload["sessionId"])
        self.assertEqual("corr-1", payload["correlationId"])
        self.assertEqual(25.0, payload["latency"]["retrieval"])
        self.assertEqual(150.0, payload["latency"]["total"])
        self.assertEqual(1, payload["citations"][0]["index"])
        self.assertNotIn("notePath", payload["citations"][0])
        self.assertEqual(1, payload["retrieval"]["blocksInContext"])

    def test_rag_query_returns_typed_error_when_runtime_state_is_missing(self) -> None:
        result = asyncio.run(
            rag_module.rag_query(
                models.RagQueryRequest(query="question", session_id="session-1"),
                _Handle({}),
            )
        )

        payload = result.model_dump(by_alias=True, exclude_none=True)
        self.assertEqual("error", payload["status"])
        self.assertEqual("knowledge_unavailable", payload["error"]["code"])
        self.assertEqual("session-1", payload["sessionId"])

    def test_build_and_status_expose_lexical_counts_only(self) -> None:
        runtime = SimpleNamespace(
            rebuild=Mock(
                return_value=knowledge_models.IndexStats(
                    notes_seen=2,
                    notes_indexed=2,
                    notes_unchanged=0,
                    notes_failed=1,
                    blocks_indexed=7,
                    blocks_deleted=0,
                    duration_ms=12.5,
                )
            ),
            status=Mock(
                return_value=knowledge_models.IndexStatus(
                    state="ready",
                    notes_indexed=2,
                    blocks_indexed=7,
                    failed_notes=1,
                    last_rebuilt_at="2026-07-24T12:00:00Z",
                    message="Local search index is ready",
                )
            ),
        )
        handle = _Handle({runtime_module.KnowledgeRuntimeService: runtime})

        build = asyncio.run(
            rag_module.rag_build_index(models.RagBuildIndexRequest(), handle)
        )
        status = asyncio.run(rag_module.rag_status(handle))

        build_payload = build.model_dump(by_alias=True, exclude_none=True)
        status_payload = status.model_dump(by_alias=True, exclude_none=True)

        self.assertEqual(
            {
                "status",
                "state",
                "notesIndexed",
                "blocksIndexed",
                "failedNotes",
                "lastRebuiltAt",
                "message",
            },
            set(build_payload),
        )
        self.assertEqual(
            {
                "state",
                "notesIndexed",
                "blocksIndexed",
                "failedNotes",
                "lastRebuiltAt",
                "message",
            },
            set(status_payload),
        )
        self.assertNotIn("graphNodes", build_payload)
        self.assertNotIn("faissVectors", status_payload)

    def test_search_fast_combines_title_hits_with_lexical_block_hits(self) -> None:
        runtime = SimpleNamespace(
            index=SimpleNamespace(
                search=Mock(
                    return_value=(
                        knowledge_models.KnowledgeHit(
                            block_id="block-1",
                            note_id="note-2",
                            note_title="Beta note",
                            block_type="text",
                            content="Alpha appears in this block",
                            rank=1,
                            relevance_score=0.8,
                        ),
                    )
                )
            )
        )
        vault_service = SimpleNamespace(
            get_sidebar_data=Mock(
                return_value=[
                    vault_index.NoteMetadata(
                        note_id="note-1",
                        note_title="Alpha note",
                        note_version="1.0",
                        note_dir=Path("."),
                    ),
                    vault_index.NoteMetadata(
                        note_id="note-3",
                        note_title="Gamma note",
                        note_version="1.0",
                        note_dir=Path("."),
                    ),
                ]
            )
        )
        handle = _Handle(
            {
                runtime_module.KnowledgeRuntimeService: runtime,
                search_module.VaultService: vault_service,
            }
        )

        result = asyncio.run(
            search_module.search_fast(models.SearchRequest(query="alpha", limit=5), handle)
        )

        self.assertEqual("ok", result.status)
        self.assertEqual("fts5", result.strategy)
        self.assertEqual(["note", "block"], [item.result_type for item in result.results])
        self.assertEqual("note-1", result.results[0].note_id)
        self.assertEqual("block-1", result.results[1].block_id)

    def test_search_deep_returns_explicit_unsupported_baseline(self) -> None:
        result = asyncio.run(
            search_module.search_deep(models.SearchRequest(query="alpha"), _Handle({}))
        )

        self.assertEqual("unsupported", result.status)
        self.assertEqual("unsupported", result.strategy)
        self.assertEqual([], result.results)


if __name__ == "__main__":
    unittest.main()
