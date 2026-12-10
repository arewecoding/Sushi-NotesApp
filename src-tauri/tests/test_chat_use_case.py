"""Unit tests for the platform-independent grounded chat use case."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from sushi.application.chat.contracts import (
    ChatCommand,
    ChatErrorCode,
    GeneratedAnswer,
    RetrievedContext,
    RetrievedEvidence,
)
from sushi.application.chat.errors import GenerationFailed
from sushi.application.chat.use_case import ChatUseCase


def _evidence(block_id: str) -> RetrievedEvidence:
    return RetrievedEvidence(
        block_id=block_id,
        note_id=f"note-{block_id}",
        note_title=f"Note {block_id}",
        excerpt=f"Excerpt {block_id}",
        relevance_score=0.9,
    )


def _context(*evidence: RetrievedEvidence) -> RetrievedContext:
    return RetrievedContext(
        query_original="question",
        query_optimized="optimized question",
        strategy="direct_recall",
        prompt_context="numbered context",
        evidence=tuple(evidence),
        blocks_retrieved=4,
        blocks_reranked=2,
        context_truncated=False,
        latency={"retrieval": 0.05},
    )


class ChatUseCaseTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.retriever = SimpleNamespace(retrieve=AsyncMock())
        self.generator = SimpleNamespace(generate=AsyncMock())
        self.conversations = SimpleNamespace(
            load_recent=AsyncMock(return_value=()),
            append_exchange=AsyncMock(),
        )
        self.ids = Mock()
        self.ids.new_id.side_effect = ["chat_run-1", "correlation-1"]
        self.clock = Mock()
        self.clock.monotonic.side_effect = [10.0, 10.2]
        self.use_case = ChatUseCase(
            retriever=self.retriever,
            generator=self.generator,
            conversations=self.conversations,
            ids=self.ids,
            clock=self.clock,
            max_citations=2,
        )

    async def test_success_is_grounded_and_citations_follow_context_order(self) -> None:
        first, second, third = _evidence("first"), _evidence("second"), _evidence("third")
        self.retriever.retrieve.return_value = _context(first, second, third)
        self.generator.generate.return_value = GeneratedAnswer(
            text="Grounded answer",
            model="test-model",
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
        )

        result = await self.use_case.execute(ChatCommand("  question  ", "session-1"))

        self.assertEqual("ok", result.status)
        self.assertTrue(result.grounded)
        self.assertEqual(["first", "second"], [item.block_id for item in result.citations])
        self.assertEqual([1, 2], [item.index for item in result.citations])
        self.conversations.load_recent.assert_awaited_once_with(
            "session-1", limit=12
        )
        self.retriever.retrieve.assert_awaited_once_with(
            "question",
            history=(),
            scope="vault",
            note_id=None,
        )
        self.conversations.append_exchange.assert_awaited_once_with(
            "session-1",
            user_message="question",
            assistant_message="Grounded answer",
            run_id="chat_run-1",
        )

    async def test_note_scope_is_passed_to_retrieval(self) -> None:
        self.retriever.retrieve.return_value = _context(_evidence("first"))
        self.generator.generate.return_value = GeneratedAnswer(
            text="Grounded answer",
            model="test-model",
        )

        await self.use_case.execute(
            ChatCommand(
                "question",
                "session-1",
                scope="note",
                note_id="note-123",
            )
        )

        self.retriever.retrieve.assert_awaited_once_with(
            "question",
            history=(),
            scope="note",
            note_id="note-123",
        )

    async def test_no_context_skips_generation_and_returns_success(self) -> None:
        self.retriever.retrieve.return_value = _context()

        result = await self.use_case.execute(ChatCommand("question", "session-1"))

        self.assertEqual("ok", result.status)
        self.assertFalse(result.grounded)
        self.assertEqual("no_context", result.strategy)
        self.assertEqual((), result.citations)
        self.generator.generate.assert_not_awaited()
        self.conversations.append_exchange.assert_awaited_once()

    async def test_blank_query_is_rejected_without_calling_ports(self) -> None:
        result = await self.use_case.execute(ChatCommand("  ", "session-1"))

        self.assertEqual("error", result.status)
        self.assertEqual(ChatErrorCode.INVALID_REQUEST, result.error.code)
        self.conversations.load_recent.assert_not_awaited()
        self.retriever.retrieve.assert_not_awaited()
        self.generator.generate.assert_not_awaited()

    async def test_note_scope_requires_note_id(self) -> None:
        result = await self.use_case.execute(
            ChatCommand("question", "session-1", scope="note")
        )

        self.assertEqual("error", result.status)
        self.assertEqual(ChatErrorCode.INVALID_REQUEST, result.error.code)
        self.retriever.retrieve.assert_not_awaited()
        self.generator.generate.assert_not_awaited()

    async def test_vault_scope_rejects_note_id(self) -> None:
        result = await self.use_case.execute(
            ChatCommand(
                "question",
                "session-1",
                scope="vault",
                note_id="note-123",
            )
        )

        self.assertEqual("error", result.status)
        self.assertEqual(ChatErrorCode.INVALID_REQUEST, result.error.code)
        self.retriever.retrieve.assert_not_awaited()
        self.generator.generate.assert_not_awaited()

    async def test_generation_failure_returns_safe_error_without_persisting(self) -> None:
        self.retriever.retrieve.return_value = _context(_evidence("one"))
        self.generator.generate.side_effect = GenerationFailed(
            "provider leaked credential=secret-value"
        )

        result = await self.use_case.execute(ChatCommand("question", "session-1"))

        self.assertEqual("error", result.status)
        self.assertEqual(ChatErrorCode.GENERATION_FAILED, result.error.code)
        self.assertNotIn("secret-value", result.error.message)
        self.conversations.append_exchange.assert_not_awaited()

    async def test_unexpected_failure_does_not_leak_exception_text(self) -> None:
        self.conversations.load_recent.side_effect = RuntimeError(
            "database password=secret-value"
        )

        result = await self.use_case.execute(ChatCommand("question", "session-1"))

        self.assertEqual(ChatErrorCode.INTERNAL_ERROR, result.error.code)
        self.assertNotIn("secret-value", result.error.message)

    async def test_cancellation_is_not_converted_to_an_error_result(self) -> None:
        self.conversations.load_recent.side_effect = asyncio.CancelledError()

        with self.assertRaises(asyncio.CancelledError):
            await self.use_case.execute(ChatCommand("question", "session-1"))


if __name__ == "__main__":
    unittest.main()
