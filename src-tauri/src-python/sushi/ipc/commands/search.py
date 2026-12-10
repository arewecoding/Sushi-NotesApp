"""Lexical search IPC command handlers."""

from __future__ import annotations

from pytauri import AppHandle, Manager

from sushi.application.chat import KnowledgeRuntimeService
from sushi.cache_db import NoteMetadata
from sushi.domains.knowledge.models import KnowledgeHit
from sushi.logger import LogLevel, LogSource, sys_log
from sushi.models import SearchRequest, SearchResponse, SearchResultItem
from sushi.vault_service import VaultService
from sushi.ipc.registry import commands


def _runtime_or_none(app_handle: AppHandle) -> KnowledgeRuntimeService | None:
    try:
        return Manager.state(app_handle, KnowledgeRuntimeService)
    except Exception:
        return None


def _title_match_rank(note: NoteMetadata, query: str) -> tuple[int, str, str] | None:
    title = note.note_title.casefold()
    phrase = query.strip().casefold()
    if not phrase:
        return None
    terms = [part for part in phrase.split() if part]
    if phrase in title:
        return (0, title, note.note_id)
    if terms and all(term in title for term in terms):
        return (1, title, note.note_id)
    return None


def _title_hits(
    notes: list[NoteMetadata],
    query: str,
    *,
    limit: int,
) -> list[SearchResultItem]:
    ranked = []
    for note in notes:
        rank = _title_match_rank(note, query)
        if rank is None:
            continue
        ranked.append((rank, note))
    ranked.sort(key=lambda item: item[0])
    return [
        SearchResultItem(
            result_type="note",
            note_id=note.note_id,
            note_title=note.note_title,
            score=1.0 if rank[0] == 0 else 0.9,
        )
        for rank, note in ranked[:limit]
    ]


def _block_hits(
    hits: tuple[KnowledgeHit, ...],
    *,
    limit: int,
) -> list[SearchResultItem]:
    return [
        SearchResultItem(
            result_type="block",
            note_id=hit.note_id,
            note_title=hit.note_title,
            block_id=hit.block_id,
            block_snippet=hit.content[:240],
            score=hit.relevance_score,
        )
        for hit in hits[:limit]
    ]


@commands.command()
async def search_fast(body: SearchRequest, app_handle: AppHandle) -> SearchResponse:
    """Fast local lexical search over note titles and indexed note blocks."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        runtime = _runtime_or_none(app_handle)

        limit = max(1, body.limit)
        title_results = _title_hits(vault_service.get_sidebar_data(), body.query, limit=limit)
        block_results: list[SearchResultItem] = []
        if runtime is not None:
            block_results = _block_hits(
                runtime.index.search(body.query, limit=limit),
                limit=limit,
            )

        results = (title_results + block_results)[:limit]
        sys_log.log(
            LogSource.API,
            LogLevel.DEBUG,
            f"search_fast: query='{body.query}' results={len(results)}",
        )
        return SearchResponse(
            status="ok",
            strategy="fts5",
            message="Fast lexical search searched note titles and indexed blocks.",
            results=results,
        )
    except Exception as exc:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"search_fast failed: {exc}")
        return SearchResponse(
            status="error",
            strategy="fts5",
            message="Fast lexical search is temporarily unavailable.",
        )


@commands.command()
async def search_deep(body: SearchRequest, app_handle: AppHandle) -> SearchResponse:
    """Explicit placeholder for retired semantic search during the migration window."""
    del body, app_handle
    return SearchResponse(
        status="unsupported",
        strategy="unsupported",
        message=(
            "Semantic deep search has been retired for the lexical baseline. "
            "Use fast search or grounded chat instead."
        ),
    )
