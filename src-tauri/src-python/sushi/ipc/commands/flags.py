"""Flags IPC command handlers."""

from typing import Dict, Any
from sushi.logger import sys_log, LogSource, LogLevel
from sushi.ipc.registry import commands


@commands.command()
async def get_feature_flags() -> Dict[str, Any]:
    """Returns the merged feature flags (defaults + user overrides)."""
    try:
        from sushi.flags import get_all_flags

        return get_all_flags()
    except Exception as e:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"get_feature_flags failed: {e}")
        raise
