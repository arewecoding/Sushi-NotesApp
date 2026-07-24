"""Chat adapters for the basic local lexical knowledge index."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Sequence

from sushi.application.chat.contracts import (
    ChatScope,
    ChatTurn,
    RetrievedContext,
    RetrievedEvidence,
)
from sushi.application.chat.errors import RetrievalFailed
from sushi.domains.knowledge.index import KnowledgeIndex


class FtsRetrieverAdapter:
    """Map deterministic local search results to grounded chat evidence."""

    def __init__(
        self,
        index: KnowledgeIndex,
        *,
        limit: int = 8,
        context_chars: int = 16_000,
        excerpt_chars: int = 240,
    ) -> None:
        self._index = index
        self._limit = limit
        self._context_chars = context_chars
        self._excerpt_chars = excerpt_chars

    async def retrieve(
        self,
        query: str,
        *,
        history: Sequence[ChatTurn],
        scope: ChatScope = "vault",
        note_id: str | None = None,
    ) -> RetrievedContext:
        del history
        started = time.perf_counter()
        try:
            scoped_note_id = note_id if scope == "note" else None
            hits = await asyncio.to_thread(
                self._index.search,
                query,
                limit=self._limit,
                note_id=scoped_note_id,
            )
        except Exception as exc:
            raise RetrievalFailed() from exc

        evidence: list[RetrievedEvidence] = []
        sections: list[str] = []
        used = 0
        truncated = False
        for hit in hits:
            section = f"[{len(evidence) + 1}] {hit.note_title}\n{hit.content}\n"
            if used + len(section) > self._context_chars:
                truncated = True
                break
            used += len(section)
            sections.append(section)
            evidence.append(
                RetrievedEvidence(
                    block_id=hit.block_id,
                    note_id=hit.note_id,
                    note_title=hit.note_title,
                    excerpt=self._excerpt(hit.content),
                    relevance_score=hit.relevance_score,
                )
            )
        return RetrievedContext(
            query_original=query,
            query_optimized=query,
            strategy="fts5",
            prompt_context="\n".join(sections),
            evidence=tuple(evidence),
            blocks_retrieved=len(hits),
            blocks_reranked=0,
            context_truncated=truncated,
            latency={"retrieval": time.perf_counter() - started},
        )

    def _excerpt(self, content: str) -> str:
        plain = re.sub(r"\s+", " ", content).strip()
        if len(plain) <= self._excerpt_chars:
            return plain
        return plain[: self._excerpt_chars - 1].rstrip() + "…"
