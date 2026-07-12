"""Rag IPC command handlers."""

import asyncio
from pytauri import AppHandle, Manager
from sushi.rag_service import RAGService
from sushi.agent_service import AgentService
from sushi.models import RagQueryRequest, RagQueryResponse, RagBuildIndexRequest, RagBuildIndexResponse, RagStatusResponse
from sushi.logger import sys_log, LogSource, LogLevel
from sushi.ipc.registry import commands


@commands.command()
async def rag_query(body: RagQueryRequest, app_handle: AppHandle) -> RagQueryResponse:
    """
    Run a query through the Orchestrator Agent.
    Replaces the legacy GraphRAG pipeline for now.
    """
    try:
        agent_service: AgentService = Manager.state(app_handle, AgentService)

        # AgentService.query is async so we await directly
        answer = await agent_service.query(body.query, body.session_id)

        return RagQueryResponse(
            answer=answer,
            strategy="orchestrator",
            query_original=body.query,
            query_optimized=body.query,
            blocks_retrieved=0,
            blocks_reranked=0,
            blocks_in_context=0,
            context_truncated=False,
            latency={},
            rag_enabled=True,
        )
    except Exception as e:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"rag_query failed: {e}")
        return RagQueryResponse(
            answer=f"Agent Query failed: {e}",
            strategy="error",
            query_original=body.query,
            query_optimized=body.query,
            blocks_retrieved=0,
            blocks_reranked=0,
            blocks_in_context=0,
            context_truncated=False,
            latency={},
            rag_enabled=False,
        )

@commands.command()
async def rag_build_index(
    body: RagBuildIndexRequest, app_handle: AppHandle
) -> RagBuildIndexResponse:
    """
    Trigger a full rebuild of the RAG index over the entire vault.

    This calls the Gemini embedding API for every block in the vault — it may
    take from a few seconds to a few minutes depending on vault size.
    Runs in a background thread so the UI stays responsive.
    """
    try:
        rag_service: RAGService = Manager.state(app_handle, RAGService)
        result = await asyncio.to_thread(rag_service.build_index)
        sys_log.log(
            LogSource.API,
            LogLevel.INFO,
            f"rag_build_index: {result}",
        )
        return RagBuildIndexResponse(**result)
    except Exception as e:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"rag_build_index failed: {e}")
        return RagBuildIndexResponse(
            status="error",
            notes_indexed=0,
            blocks_indexed=0,
            graph_nodes=0,
            graph_edges=0,
            rag_enabled=False,
            message=str(e),
        )

@commands.command()
async def rag_status(app_handle: AppHandle) -> RagStatusResponse:
    """
    Return a health snapshot of the RAG index (fast, no API calls).

    Useful for the frontend to show whether RAG is available and how many
    notes are indexed.
    """
    try:
        rag_service: RAGService = Manager.state(app_handle, RAGService)
        result = rag_service.status()
        return RagStatusResponse(**result)
    except Exception as e:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"rag_status failed: {e}")
        return RagStatusResponse(
            rag_enabled=False,
            faiss_vectors=0,
            tombstone_ratio=0.0,
            graph_nodes=0,
            graph_edges=0,
            message=str(e),
        )
