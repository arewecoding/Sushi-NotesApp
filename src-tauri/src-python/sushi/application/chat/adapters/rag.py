"""Adapters from the chat application ports to Sushi's RAG domain."""

from __future__ import annotations

import asyncio
import re
from typing import Sequence

from sushi.application.chat.contracts import (
    ChatScope,
    ChatTurn,
    GeneratedAnswer,
    RetrievedContext,
    RetrievedEvidence,
)
from sushi.application.chat.errors import (
    GenerationFailed,
    KnowledgeUnavailable,
    RetrievalFailed,
)
from sushi.domains.rag.context import AssembledContext
from sushi.domains.rag.errors import (
    RagGenerationError,
    RagRetrievalError,
    RagUnavailableError,
)
from sushi.domains.rag.service import RAGService


class RagRetrieverAdapter:
    """Retrieve the exact note blocks assembled by ``RAGPipeline``."""

    def __init__(self, service: RAGService, *, excerpt_chars: int = 240) -> None:
        self._service = service
        self._excerpt_chars = excerpt_chars

    async def retrieve(
        self,
        query: str,
        *,
        history: Sequence[ChatTurn],
        scope: ChatScope = "vault",
        note_id: str | None = None,
    ) -> RetrievedContext:
        del history, scope, note_id
        try:
            result = await asyncio.to_thread(self._service.retrieve, query)
        except RagUnavailableError as exc:
            raise KnowledgeUnavailable() from exc
        except RagRetrievalError as exc:
            raise RetrievalFailed() from exc

        if result.strategy not in ("direct_recall", "contextual_traversal"):
            raise RetrievalFailed("Unknown retrieval strategy")

        evidence = tuple(
            RetrievedEvidence(
                block_id=item.block_id,
                note_id=item.note_id,
                note_title=self._service.resolve_note_title(item.note_id),
                excerpt=self._excerpt(item.content),
                relevance_score=item.relevance_score,
            )
            for item in result.evidence
        )
        return RetrievedContext(
            query_original=result.query_original,
            query_optimized=result.query_optimized,
            strategy=result.strategy,
            prompt_context=result.context.context_text,
            evidence=evidence,
            blocks_retrieved=result.blocks_retrieved,
            blocks_reranked=result.blocks_reranked,
            context_truncated=result.context.truncated,
            latency=result.latency,
        )

    def _excerpt(self, content: str) -> str:
        plain = re.sub(r"\s+", " ", content).strip()
        if len(plain) <= self._excerpt_chars:
            return plain
        return plain[: self._excerpt_chars - 1].rstrip() + "…"


class RagAnswerGeneratorAdapter:
    """Generate a note-grounded answer from retrieved application context."""

    def __init__(self, service: RAGService, *, history_chars: int = 6_000) -> None:
        self._service = service
        self._history_chars = history_chars

    async def generate(
        self,
        *,
        query: str,
        context: RetrievedContext,
        history: Sequence[ChatTurn],
    ) -> GeneratedAnswer:
        prompt_context = self._with_history(context.prompt_context, history)
        assembled = AssembledContext(
            context_text=prompt_context,
            block_ids=[item.block_id for item in context.evidence],
            total_tokens_est=max(1, len(prompt_context) // 4),
            truncated=context.context_truncated,
            metadata={"strategy": context.strategy},
        )
        try:
            response = await asyncio.to_thread(self._service.synthesize, assembled)
        except RagUnavailableError as exc:
            raise KnowledgeUnavailable() from exc
        except RagGenerationError as exc:
            raise GenerationFailed() from exc

        usage = response.usage
        return GeneratedAnswer(
            text=response.answer,
            model=response.model,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            total_tokens=usage.get("total_tokens"),
        )

    def _with_history(
        self,
        prompt_context: str,
        history: Sequence[ChatTurn],
    ) -> str:
        if not history:
            return prompt_context

        lines = [f"{turn.role.title()}: {turn.content}" for turn in history]
        history_text = "\n".join(lines)[-self._history_chars :]
        return (
            f"{prompt_context}\n\n"
            "=== RECENT CONVERSATION ===\n"
            f"{history_text}\n"
            "=== END CONVERSATION ==="
        )
