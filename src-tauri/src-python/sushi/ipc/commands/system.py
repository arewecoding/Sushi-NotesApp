"""System IPC command handlers."""

from sushi.ipc.registry import commands


@commands.command()
async def exit_app_cmd() -> dict:
    import sys
    sys.exit(0)
