"""Tests for RAG and local-runtime chat adapters."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from sushi.application.chat.adapters.rag import (
    RagAnswerGeneratorAdapter,
    RagRetrieverAdapter,
)
from sushi.application.chat.adapters.runtime import InMemoryConversationStore
from sushi.application.chat.contracts import ChatTurn
from sushi.application.chat.errors import GenerationFailed, KnowledgeUnavailable
from sushi.domains.rag.context import AssembledContext
from sushi.domains.rag.errors import RagGenerationError, RagUnavailableError
from sushi.domains.rag.llm import LLMClient
from sushi.domains.rag.results import RagEvidence, RagRetrievalResult
from sushi.domains.rag.service import RAGService


class RagChatAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_user_key_file_overrides_legacy_rag_credential(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            config_path = config_dir / "rag_config.json"
            config_path.write_text(
                json.dumps({"google_api_key": "legacy-key"}),
                encoding="utf-8",
            )
            (config_dir / "google_api_key.json").write_text(
                json.dumps({"google_api_key": "settings-key"}),
                encoding="utf-8",
            )

            config = RAGService._resolve_config(config_path)

        self.assertEqual("settings-key", config.google_api_key)

    async def test_retriever_maps_only_context_evidence_without_paths(self) -> None:
        service = Mock()
        service.resolve_note_title.return_value = "Architecture Notes"
        service.retrieve.return_value = RagRetrievalResult(
            query_original="question",
            query_optimized="optimized",
            strategy="direct_recall",
            context=AssembledContext(
                context_text="context",
                block_ids=["block-1"],
                total_tokens_est=10,
                truncated=False,
                metadata={},
            ),
            evidence=(
                RagEvidence(
                    block_id="block-1",
                    note_id="note-1",
                    note_path="C:/private/vault/secret.jnote",
                    content="A   useful\nexcerpt",
                    block_type="text",
                    relevance_score=0.91,
                ),
            ),
            blocks_retrieved=3,
            blocks_reranked=1,
            latency={"retrieval": 0.1},
        )

        result = await RagRetrieverAdapter(service).retrieve("question", history=())

        self.assertEqual("Architecture Notes", result.evidence[0].note_title)
        self.assertEqual("A useful excerpt", result.evidence[0].excerpt)
        self.assertFalse(hasattr(result.evidence[0], "note_path"))

    async def test_retriever_maps_unavailable_to_safe_application_error(self) -> None:
        service = Mock()
        service.retrieve.side_effect = RagUnavailableError("key=secret-value")

        with self.assertRaises(KnowledgeUnavailable) as raised:
            await RagRetrieverAdapter(service).retrieve("question", history=())

        self.assertNotIn("secret-value", raised.exception.safe_message)

    async def test_generator_includes_bounded_history_and_usage(self) -> None:
        service = Mock()
        service.synthesize.return_value = SimpleNamespace(
            answer="answer",
            model="model",
            usage={
                "prompt_tokens": 10,
                "completion_tokens": 4,
                "total_tokens": 14,
            },
        )
        context = SimpleNamespace(
            prompt_context="note context",
            evidence=(SimpleNamespace(block_id="block-1"),),
            context_truncated=False,
            strategy="direct_recall",
        )
        history = (ChatTurn(role="user", content="earlier question"),)

        result = await RagAnswerGeneratorAdapter(service).generate(
            query="question",
            context=context,
            history=history,
        )

        assembled = service.synthesize.call_args.args[0]
        self.assertIn("earlier question", assembled.context_text)
        self.assertEqual(14, result.total_tokens)

    async def test_generator_maps_provider_failure_without_leaking_details(self) -> None:
        service = Mock()
        service.synthesize.side_effect = RagGenerationError(
            "provider credential=secret-value"
        )
        context = SimpleNamespace(
            prompt_context="note context",
            evidence=(SimpleNamespace(block_id="block-1"),),
            context_truncated=False,
            strategy="direct_recall",
        )

        with self.assertRaises(GenerationFailed) as raised:
            await RagAnswerGeneratorAdapter(service).generate(
                query="question",
                context=context,
                history=(),
            )

        self.assertNotIn("secret-value", raised.exception.safe_message)

    async def test_llm_client_raises_typed_failure_instead_of_error_answer(self) -> None:
        client = object.__new__(LLMClient)
        client.config = SimpleNamespace(
            google_api_key="test-key",
            llm_model="test-model",
        )
        client.hp = SimpleNamespace(synthesis_temperature=0.0)
        provider = Mock()
        provider.models.generate_content.side_effect = RuntimeError(
            "credential=secret-value"
        )
        client._client = provider
        context = AssembledContext(
            context_text="context",
            block_ids=["block-1"],
            total_tokens_est=2,
            truncated=False,
            metadata={},
        )

        with self.assertRaises(RagGenerationError):
            client.synthesize(context)

    async def test_conversation_store_is_bounded_and_session_isolated(self) -> None:
        store = InMemoryConversationStore(max_turns_per_session=2)
        await store.append_exchange(
            "one",
            user_message="old question",
            assistant_message="old answer",
            run_id="run-1",
        )
        await store.append_exchange(
            "one",
            user_message="new question",
            assistant_message="new answer",
            run_id="run-2",
        )
        await store.append_exchange(
            "two",
            user_message="other question",
            assistant_message="other answer",
            run_id="run-3",
        )

        first = await store.load_recent("one", limit=12)
        second = await store.load_recent("two", limit=12)

        self.assertEqual(["new question", "new answer"], [t.content for t in first])
        self.assertEqual(
            ["other question", "other answer"],
            [t.content for t in second],
        )


if __name__ == "__main__":
    unittest.main()
