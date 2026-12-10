"""Compatibility facade for Sushi's IPC command registry.

Handlers live in :mod:`sushi.ipc.commands`. Importing this module registers all
handlers and preserves the historical ``from sushi.commands import commands``
contract during the package migration.
"""

from sushi.ipc.registry import commands
from sushi.ipc.commands import (
    agents,
    diagnostics,
    flags,
    notes,
    vault,
    rag,
    search,
    settings,
    canvas,
    tables,
    system,
    pdf,
)

__all__ = ["commands"]
