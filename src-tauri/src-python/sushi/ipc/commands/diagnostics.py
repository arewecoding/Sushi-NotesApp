"""Diagnostics IPC command handlers."""

import structlog

from sushi.models import LogErrorPayload, FrontendLogPayload, ok
from sushi.ipc.registry import commands

log = structlog.get_logger(__name__)


@commands.command()
async def log_error_cmd(body: LogErrorPayload) -> dict:
    """Log errors reported by the frontend or WASM engine."""
    try:
        log.error(
            "client_error",
            log_source=body.source,
            message=body.message,
            stack=body.stack,
            timestamp=body.timestamp,
        )
        return ok({})
    except Exception as e:
        log.error("log_error_cmd_failed", error=str(e))
        return ok({})

@commands.command()
async def frontend_log_cmd(body: FrontendLogPayload) -> dict:
    """Logs coming from the Svelte frontend."""
    try:
        # We explicitly inject "SVELTE_UI" as the source and use the JS log level.
        # This will pipe directly into the python StructLog / logging infra.
        log_method = getattr(log, body.level if body.level in ['debug', 'info', 'warn', 'error'] else 'info', log.info)
        log_method(
            body.message,
            log_source="SVELTE_UI",
            js_timestamp=body.timestamp
        )
        return ok({})
    except Exception as e:
        log.error("frontend_log_cmd_failed", error=str(e))
        return ok({})
