"""Grounded chat IPC command handlers."""

from __future__ import annotations

import asyncio

from pytauri import AppHandle, Manager

from sushi.application.chat import ChatCommand, KnowledgeRuntimeService
from sushi.logger import LogLevel, LogSource, sys_log
from sushi.models import (
    RagBuildIndexRequest,
    RagBuildIndexResponse,
    RagCitation,
    RagError,
    RagQueryRequest,
    RagQueryResponse,
    RagRetrievalStats,
    RagStatusResponse,
    RagUsage,
)
from sushi.ipc.registry import commands


def _latency_ms(stages: dict[str, float]) -> dict[str, float]:
    return {name: round(value * 1000, 3) for name, value in stages.items()}


def _runtime_or_none(app_handle: AppHandle) -> KnowledgeRuntimeService | None:
    try:
        return Manager.state(app_handle, KnowledgeRuntimeService)
    except Exception:
        return None


def _runtime_unavailable_error(
    *,
    session_id: str,
    correlation_id: str,
) -> RagQueryResponse:
    return RagQueryResponse(
        status="error",
        run_id="runtime-unavailable",
        session_id=session_id,
        correlation_id=correlation_id,
        error=RagError(
            code="knowledge_unavailable",
            message="The local knowledge runtime is unavailable. Restart the app and try again.",
            retryable=True,
        ),
    )


@commands.command()
async def rag_query(body: RagQueryRequest, app_handle: AppHandle) -> RagQueryResponse:
    """Run one grounded chat turn against the lexical knowledge runtime."""
    session_id = body.session_id.strip() or "default_session"
    correlation_id = (body.correlation_id or "").strip() or "correlation-missing"
    try:
        runtime = _runtime_or_none(app_handle)
        if runtime is None:
            return _runtime_unavailable_error(
                session_id=session_id,
                correlation_id=correlation_id,
            )

        result = await runtime.chat.execute(
            ChatCommand(
                query=body.query,
                session_id=session_id,
                scope=body.scope,
                note_id=body.note_id,
                correlation_id=body.correlation_id,
            )
        )

        if result.status == "ok":
            return RagQueryResponse(
                status="ok",
                run_id=result.run_id,
                session_id=result.session_id,
                correlation_id=result.correlation_id,
                answer=result.answer,
                grounded=result.grounded,
                strategy=result.strategy,
                query_original=result.query_original,
                query_optimized=result.query_optimized,
                citations=[
                    RagCitation(
                        index=item.index,
                        note_id=item.note_id,
                        block_id=item.block_id,
                        note_title=item.note_title,
                        excerpt=item.excerpt,
                        relevance_score=item.relevance_score,
                    )
                    for item in result.citations
                ],
                retrieval=RagRetrievalStats(
                    blocks_retrieved=result.retrieval.blocks_retrieved,
                    blocks_reranked=result.retrieval.blocks_reranked,
                    blocks_in_context=result.retrieval.blocks_in_context,
                    context_truncated=result.retrieval.context_truncated,
                ),
                model=result.model,
                usage=(
                    RagUsage(
                        prompt_tokens=result.usage.prompt_tokens,
                        completion_tokens=result.usage.completion_tokens,
                        total_tokens=result.usage.total_tokens,
                    )
                    if result.usage is not None
                    else None
                ),
                latency=_latency_ms(result.latency),
            )

        return RagQueryResponse(
            status="error",
            run_id=result.run_id,
            session_id=result.session_id,
            correlation_id=result.correlation_id,
            error=RagError(
                code=result.error.code.value,
                message=result.error.message,
                retryable=result.error.retryable,
            ),
            latency=_latency_ms(result.latency),
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"rag_query failed: {exc}")
        return RagQueryResponse(
            status="error",
            run_id="internal-error",
            session_id=session_id,
            correlation_id=correlation_id,
            error=RagError(
                code="internal_error",
                message="The assistant encountered an unexpected error.",
                retryable=True,
            ),
        )


@commands.command()
async def rag_build_index(
    body: RagBuildIndexRequest, app_handle: AppHandle
) -> RagBuildIndexResponse:
    """Trigger a full rebuild of the lexical index over the configured vault."""
    del body
    runtime = _runtime_or_none(app_handle)
    if runtime is None:
        return RagBuildIndexResponse(
            status="error",
            state="failed",
            notes_indexed=0,
            blocks_indexed=0,
            failed_notes=0,
            message="The local knowledge runtime is unavailable. Restart the app and try again.",
        )

    try:
        stats = await asyncio.to_thread(runtime.rebuild)
        state = runtime.status()
        sys_log.log(
            LogSource.API,
            LogLevel.INFO,
            "rag_build_index completed lexical rebuild",
            meta={
                "state": state.state,
                "notes_indexed": stats.notes_indexed,
                "blocks_indexed": stats.blocks_indexed,
                "failed_notes": state.failed_notes,
            },
        )
        return RagBuildIndexResponse(
            status="ok",
            state=state.state,
            notes_indexed=stats.notes_indexed,
            blocks_indexed=stats.blocks_indexed,
            failed_notes=state.failed_notes,
            last_rebuilt_at=state.last_rebuilt_at,
            message=state.message,
        )
    except Exception as exc:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"rag_build_index failed: {exc}")
        state = runtime.status()
        return RagBuildIndexResponse(
            status="error",
            state=state.state,
            notes_indexed=state.notes_indexed,
            blocks_indexed=state.blocks_indexed,
            failed_notes=state.failed_notes,
            last_rebuilt_at=state.last_rebuilt_at,
            message=state.message,
        )


@commands.command()
async def rag_status(app_handle: AppHandle) -> RagStatusResponse:
    """Return a lexical index status snapshot."""
    runtime = _runtime_or_none(app_handle)
    if runtime is None:
        return RagStatusResponse(
            state="failed",
            notes_indexed=0,
            blocks_indexed=0,
            failed_notes=0,
            message="The local knowledge runtime is unavailable. Restart the app and try again.",
        )

    try:
        result = runtime.status()
        return RagStatusResponse(
            state=result.state,
            notes_indexed=result.notes_indexed,
            blocks_indexed=result.blocks_indexed,
            failed_notes=result.failed_notes,
            last_rebuilt_at=result.last_rebuilt_at,
            message=result.message,
        )
    except Exception as exc:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"rag_status failed: {exc}")
        return RagStatusResponse(
            state="failed",
            notes_indexed=0,
            blocks_indexed=0,
            failed_notes=0,
            message="The local knowledge runtime could not be inspected.",
        )
