from __future__ import annotations

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from sushi.application.chat.adapters.direct import DirectAnswerGeneratorAdapter
from sushi.application.chat.contracts import ChatTurn, RetrievedContext, RetrievedEvidence
from sushi.application.chat.errors import GenerationFailed, KnowledgeUnavailable


def _context() -> RetrievedContext:
    return RetrievedContext(
        query_original="question",
        query_optimized="question",
        strategy="fts5",
        prompt_context="[1] Note One\nFirst evidence\n\n[2] Note Two\nSecond evidence",
        evidence=(
            RetrievedEvidence(
                block_id="block-1",
                note_id="note-1",
                note_title="Note One",
                excerpt="First evidence",
                relevance_score=0.9,
            ),
            RetrievedEvidence(
                block_id="block-2",
                note_id="note-2",
                note_title="Note Two",
                excerpt="Second evidence",
                relevance_score=0.8,
            ),
        ),
        blocks_retrieved=2,
        blocks_reranked=0,
        context_truncated=False,
        latency={"retrieval": 0.01},
    )


def test_generate_uses_one_provider_call_and_returns_usage() -> None:
    create = AsyncMock(
        return_value=SimpleNamespace(
            model="gemini-test",
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="Answer with [1] and [2].")
                )
            ],
            usage=SimpleNamespace(
                prompt_tokens=12,
                completion_tokens=5,
                total_tokens=17,
            ),
        )
    )
    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    adapter = DirectAnswerGeneratorAdapter(client=client, model="gemini-test")
    history = (
        ChatTurn(role="user", content="Earlier question"),
        ChatTurn(role="assistant", content="Earlier answer"),
    )

    result = asyncio.run(
        adapter.generate(query="question", context=_context(), history=history)
    )

    assert result.text == "Answer with [1] and [2]."
    assert result.total_tokens == 17
    assert create.await_count == 1
    prompt = create.await_args.kwargs["messages"][1]["content"]
    assert "Earlier question" in prompt
    assert "[1] Note One" in prompt
    assert "Question:\n\nquestion" in prompt


def test_generate_maps_provider_failures_without_leaking_details() -> None:
    create = AsyncMock(side_effect=RuntimeError("credential=secret-value"))
    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    adapter = DirectAnswerGeneratorAdapter(client=client, model="gemini-test")

    with pytest.raises(GenerationFailed) as raised:
        asyncio.run(adapter.generate(query="question", context=_context(), history=()))

    assert "secret-value" not in raised.value.safe_message


def test_missing_provider_configuration_is_reported_safely() -> None:
    with TemporaryDirectory() as temp_dir:
        with pytest.raises(KnowledgeUnavailable) as raised:
            DirectAnswerGeneratorAdapter.from_config_dir(Path(temp_dir))

    assert "secret" not in raised.value.safe_message.lower()
