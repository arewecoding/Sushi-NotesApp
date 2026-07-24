from __future__ import annotations

import asyncio

from sushi.application.chat.adapters.knowledge import FtsRetrieverAdapter
from sushi.domains.knowledge.models import KnowledgeHit


class StubIndex:
    def search(self, query: str, *, limit: int = 8, note_id: str | None = None):
        assert query == "question"
        assert limit == 8
        assert note_id is None
        return (
            KnowledgeHit("b1", "n1", "Private note", "text", "Useful   evidence", 1, 0.9),
            KnowledgeHit("b2", "n2", "Second", "text", "More evidence", 2, 0.8),
        )


class ScopedStubIndex:
    def search(self, query: str, *, limit: int = 8, note_id: str | None = None):
        assert query == "question"
        assert limit == 8
        assert note_id == "n2"
        return (
            KnowledgeHit("b2", "n2", "Second", "text", "More evidence", 2, 0.8),
        )


def test_maps_fts_hits_to_ordered_context_without_paths() -> None:
    result = asyncio.run(FtsRetrieverAdapter(StubIndex()).retrieve("question", history=()))
    assert result.strategy == "fts5"
    assert result.prompt_context.startswith("[1] Private note\nUseful   evidence")
    assert [item.block_id for item in result.evidence] == ["b1", "b2"]
    assert result.evidence[0].excerpt == "Useful evidence"
    assert not hasattr(result.evidence[0], "note_path")


def test_context_budget_keeps_evidence_and_prompt_in_sync() -> None:
    result = asyncio.run(
        FtsRetrieverAdapter(StubIndex(), context_chars=40).retrieve("question", history=())
    )
    assert result.context_truncated is True
    assert len(result.evidence) == result.prompt_context.count("[")


def test_note_scope_passes_note_id_to_index_search() -> None:
    result = asyncio.run(
        FtsRetrieverAdapter(ScopedStubIndex()).retrieve(
            "question",
            history=(),
            scope="note",
            note_id="n2",
        )
    )
    assert [item.note_id for item in result.evidence] == ["n2"]
