"""Grounded note-chat orchestration with no platform dependencies."""

from __future__ import annotations

import asyncio

from sushi.application.chat.contracts import (
    ChatCommand,
    ChatError,
    ChatErrorCode,
    ChatFailure,
    ChatResult,
    ChatSuccess,
    Citation,
    RetrievalStats,
    TokenUsage,
)
from sushi.application.chat.errors import ChatPortError
from sushi.application.chat.ports import (
    AnswerGeneratorPort,
    ClockPort,
    ConversationStorePort,
    IdGeneratorPort,
    RetrieverPort,
)


class ChatUseCase:
    """Validate, retrieve, generate, cite, and persist one chat turn."""

    NO_CONTEXT_ANSWER = (
        "I couldn't find relevant indexed notes for that question. "
        "Try different wording or rebuild the note index."
    )

    def __init__(
        self,
        *,
        retriever: RetrieverPort,
        generator: AnswerGeneratorPort,
        conversations: ConversationStorePort,
        ids: IdGeneratorPort,
        clock: ClockPort,
        history_limit: int = 12,
        max_query_chars: int = 8_000,
        max_session_chars: int = 128,
        max_note_id_chars: int = 128,
        max_citations: int = 8,
    ) -> None:
        self._retriever = retriever
        self._generator = generator
        self._conversations = conversations
        self._ids = ids
        self._clock = clock
        self._history_limit = history_limit
        self._max_query_chars = max_query_chars
        self._max_session_chars = max_session_chars
        self._max_note_id_chars = max_note_id_chars
        self._max_citations = max_citations

    async def execute(self, command: ChatCommand) -> ChatResult:
        started = self._clock.monotonic()
        run_id = self._ids.new_id("chat_run")
        correlation_id = command.correlation_id or self._ids.new_id("correlation")
        query = command.query.strip()
        session_id = command.session_id.strip()
        note_id = command.note_id.strip() if command.note_id is not None else None

        validation_error = self._validate(
            query=query,
            session_id=session_id,
            scope=command.scope,
            note_id=note_id,
        )
        if validation_error is not None:
            return self._failure(
                run_id=run_id,
                session_id=session_id,
                correlation_id=correlation_id,
                error=validation_error,
                started=started,
            )

        try:
            history = await self._conversations.load_recent(
                session_id,
                limit=self._history_limit,
            )
            context = await self._retriever.retrieve(
                query,
                history=history,
                scope=command.scope,
                note_id=note_id,
            )

            if not context.evidence:
                answer = self.NO_CONTEXT_ANSWER
                await self._conversations.append_exchange(
                    session_id,
                    user_message=query,
                    assistant_message=answer,
                    run_id=run_id,
                )
                return ChatSuccess(
                    status="ok",
                    run_id=run_id,
                    session_id=session_id,
                    correlation_id=correlation_id,
                    answer=answer,
                    grounded=False,
                    strategy="no_context",
                    query_original=context.query_original,
                    query_optimized=context.query_optimized,
                    citations=(),
                    retrieval=self._retrieval_stats(context),
                    model=None,
                    usage=None,
                    latency=self._latency(context.latency, started),
                )

            generated = await self._generator.generate(
                query=query,
                context=context,
                history=history,
            )
            citations = tuple(
                Citation(
                    index=index,
                    note_id=evidence.note_id,
                    block_id=evidence.block_id,
                    note_title=evidence.note_title,
                    excerpt=evidence.excerpt,
                    relevance_score=evidence.relevance_score,
                )
                for index, evidence in enumerate(
                    context.evidence[: self._max_citations],
                    start=1,
                )
            )
            await self._conversations.append_exchange(
                session_id,
                user_message=query,
                assistant_message=generated.text,
                run_id=run_id,
            )

            return ChatSuccess(
                status="ok",
                run_id=run_id,
                session_id=session_id,
                correlation_id=correlation_id,
                answer=generated.text,
                grounded=bool(citations),
                strategy=context.strategy,
                query_original=context.query_original,
                query_optimized=context.query_optimized,
                citations=citations,
                retrieval=self._retrieval_stats(context),
                model=generated.model,
                usage=TokenUsage(
                    prompt_tokens=generated.prompt_tokens,
                    completion_tokens=generated.completion_tokens,
                    total_tokens=generated.total_tokens,
                ),
                latency=self._latency(context.latency, started),
            )
        except asyncio.CancelledError:
            raise
        except ChatPortError as exc:
            return self._failure(
                run_id=run_id,
                session_id=session_id,
                correlation_id=correlation_id,
                error=ChatError(
                    code=exc.code,
                    message=exc.safe_message,
                    retryable=exc.retryable,
                ),
                started=started,
            )
        except Exception:
            return self._failure(
                run_id=run_id,
                session_id=session_id,
                correlation_id=correlation_id,
                error=ChatError(
                    code=ChatErrorCode.INTERNAL_ERROR,
                    message="The assistant encountered an unexpected error.",
                    retryable=True,
                ),
                started=started,
            )

    def _validate(
        self,
        *,
        query: str,
        session_id: str,
        scope: str,
        note_id: str | None,
    ) -> ChatError | None:
        if not query:
            return ChatError(
                code=ChatErrorCode.INVALID_REQUEST,
                message="Enter a question before sending.",
                retryable=False,
            )
        if len(query) > self._max_query_chars:
            return ChatError(
                code=ChatErrorCode.INVALID_REQUEST,
                message=f"Questions must be {self._max_query_chars} characters or fewer.",
                retryable=False,
            )
        if not session_id or len(session_id) > self._max_session_chars:
            return ChatError(
                code=ChatErrorCode.INVALID_REQUEST,
                message="The chat session is invalid. Start a new conversation.",
                retryable=False,
            )
        if scope not in ("vault", "note"):
            return ChatError(
                code=ChatErrorCode.INVALID_REQUEST,
                message="Choose either vault or note scope before asking a question.",
                retryable=False,
            )
        if scope == "note":
            if not note_id:
                return ChatError(
                    code=ChatErrorCode.INVALID_REQUEST,
                    message="Choose a note before using current-note chat.",
                    retryable=False,
                )
            if len(note_id) > self._max_note_id_chars:
                return ChatError(
                    code=ChatErrorCode.INVALID_REQUEST,
                    message="The selected note is invalid. Reopen it and try again.",
                    retryable=False,
                )
        elif note_id is not None:
            return ChatError(
                code=ChatErrorCode.INVALID_REQUEST,
                message="Vault-wide chat cannot target a single note.",
                retryable=False,
            )
        return None

    @staticmethod
    def _retrieval_stats(context) -> RetrievalStats:
        return RetrievalStats(
            blocks_retrieved=context.blocks_retrieved,
            blocks_reranked=context.blocks_reranked,
            blocks_in_context=len(context.evidence),
            context_truncated=context.context_truncated,
        )

    def _latency(
        self,
        stages: dict[str, float],
        started: float,
    ) -> dict[str, float]:
        latency = dict(stages)
        latency["total"] = max(0.0, self._clock.monotonic() - started)
        return latency

    def _failure(
        self,
        *,
        run_id: str,
        session_id: str,
        correlation_id: str,
        error: ChatError,
        started: float,
    ) -> ChatFailure:
        return ChatFailure(
            status="error",
            run_id=run_id,
            session_id=session_id,
            correlation_id=correlation_id,
            error=error,
            latency={"total": max(0.0, self._clock.monotonic() - started)},
        )
