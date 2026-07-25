"""Chat-first Sushi agent IPC command handlers."""

from __future__ import annotations

import asyncio

from pytauri import AppHandle, Emitter, Manager

from sushi.agent_service import AgentService
from sushi.application.agents import AgentChatRequest
from sushi.logger import LogLevel, LogSource, sys_log
from sushi.models import (
    AgentChatRequestModel,
    AgentChatResponse,
    AgentStreamEventPayload,
)
from sushi.ipc.registry import commands


AGENT_STREAM_EVENT = "agent_stream"


def _service_or_none(app_handle: AppHandle) -> AgentService | None:
    try:
        return Manager.state(app_handle, AgentService)
    except Exception:
        return None


def _normalize_request(body: AgentChatRequestModel) -> AgentChatRequest:
    return AgentChatRequest(
        message=body.message,
        session_id=body.session_id,
        correlation_id=body.correlation_id,
        metadata=body.metadata,
    )


def _runtime_unavailable_response(
    *,
    session_id: str,
    correlation_id: str,
) -> AgentChatResponse:
    return AgentChatResponse(
        status="error",
        run_id="runtime-unavailable",
        session_id=session_id,
        correlation_id=correlation_id,
        assistant_name="sushi",
        output_text="The local agent runtime is unavailable. Restart the app and try again.",
        error_code="agent_unavailable",
    )


def _serialize_result(result) -> AgentChatResponse:
    return AgentChatResponse(
        status=result.status,
        run_id=result.run_id,
        session_id=result.session_id,
        correlation_id=result.correlation_id,
        assistant_name=result.assistant_name,
        output_text=result.output_text,
        summary=result.summary,
        model=result.model,
        error_code=result.error_code,
        metadata=result.metadata,
    )


def _serialize_stream_event(event) -> AgentStreamEventPayload:
    return AgentStreamEventPayload(
        type=event.type,
        run_id=event.run_id,
        session_id=event.session_id,
        correlation_id=event.correlation_id,
        assistant_name=event.assistant_name,
        text_delta=event.text_delta,
        output_text=event.output_text,
        model=event.model,
        error_code=event.error_code,
        metadata=event.metadata,
    )


@commands.command()
async def agent_chat(
    body: AgentChatRequestModel,
    app_handle: AppHandle,
) -> AgentChatResponse:
    """Run one non-streaming chat-first agent turn."""
    session_id = body.session_id.strip() or "default_session"
    correlation_id = (body.correlation_id or "").strip() or "correlation-missing"
    try:
        service = _service_or_none(app_handle)
        if service is None:
            return _runtime_unavailable_response(
                session_id=session_id,
                correlation_id=correlation_id,
            )

        result = await service.run(_normalize_request(body))
        return _serialize_result(result)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"agent_chat failed: {exc}")
        return AgentChatResponse(
            status="error",
            run_id="internal-error",
            session_id=session_id,
            correlation_id=correlation_id,
            assistant_name="sushi",
            output_text="The assistant encountered an unexpected error.",
            error_code="internal_error",
        )


@commands.command()
async def agent_chat_stream(
    body: AgentChatRequestModel,
    app_handle: AppHandle,
) -> AgentChatResponse:
    """Run one streaming chat-first agent turn and emit normalized deltas."""
    session_id = body.session_id.strip() or "default_session"
    correlation_id = (body.correlation_id or "").strip() or "correlation-missing"
    try:
        service = _service_or_none(app_handle)
        if service is None:
            return _runtime_unavailable_response(
                session_id=session_id,
                correlation_id=correlation_id,
            )

        terminal_response: AgentChatResponse | None = None

        async for event in service.stream(_normalize_request(body)):
            payload = _serialize_stream_event(event)
            Emitter.emit(app_handle, AGENT_STREAM_EVENT, payload)

            if payload.type == "completed":
                terminal_response = AgentChatResponse(
                    status="ok",
                    run_id=payload.run_id,
                    session_id=payload.session_id,
                    correlation_id=payload.correlation_id,
                    assistant_name=payload.assistant_name,
                    output_text=payload.output_text,
                    model=payload.model,
                    metadata=payload.metadata,
                )
            elif payload.type == "error":
                terminal_response = AgentChatResponse(
                    status="error",
                    run_id=payload.run_id,
                    session_id=payload.session_id,
                    correlation_id=payload.correlation_id,
                    assistant_name=payload.assistant_name,
                    output_text=payload.output_text,
                    model=payload.model,
                    error_code=payload.error_code,
                    metadata=payload.metadata,
                )

        if terminal_response is not None:
            return terminal_response

        fallback = AgentChatResponse(
            status="error",
            run_id="stream-incomplete",
            session_id=session_id,
            correlation_id=correlation_id,
            assistant_name="sushi",
            output_text="The assistant stream ended before a final response was received.",
            error_code="stream_incomplete",
        )
        Emitter.emit(
            app_handle,
            AGENT_STREAM_EVENT,
            AgentStreamEventPayload(
                type="error",
                run_id=fallback.run_id,
                session_id=fallback.session_id,
                correlation_id=fallback.correlation_id,
                assistant_name=fallback.assistant_name,
                output_text=fallback.output_text,
                error_code=fallback.error_code,
            ),
        )
        return fallback
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"agent_chat_stream failed: {exc}")
        fallback = AgentChatResponse(
            status="error",
            run_id="internal-error",
            session_id=session_id,
            correlation_id=correlation_id,
            assistant_name="sushi",
            output_text="The assistant encountered an unexpected error.",
            error_code="internal_error",
        )
        try:
            Emitter.emit(
                app_handle,
                AGENT_STREAM_EVENT,
                AgentStreamEventPayload(
                    type="error",
                    run_id=fallback.run_id,
                    session_id=fallback.session_id,
                    correlation_id=fallback.correlation_id,
                    assistant_name=fallback.assistant_name,
                    output_text=fallback.output_text,
                    error_code=fallback.error_code,
                ),
            )
        except Exception:
            pass
        return fallback
