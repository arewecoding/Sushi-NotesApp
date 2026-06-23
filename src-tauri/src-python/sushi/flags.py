"""
Sushi Feature Flags
====================
Runtime feature flags loaded from ~/.sushi/flags.json.
Call load_flags() at app startup after configure_logging().
"""

import json
from pathlib import Path
from typing import Any
import structlog

log = structlog.get_logger(__name__)

FLAGS_PATH = Path.home() / ".sushi" / "flags.json"
_flags: dict[str, Any] = {}

DEFAULT_FLAGS = {
    # ── Editor: Block types ──────────────────────────────────────
    "block_text_enabled": True,
    "block_code_enabled": True,
    "block_table_enabled": True,        # Dedicated TableBlock component
    "block_todo_enabled": True,
    "block_latex_enabled": True,
    "block_canvas_enabled": True,
    "block_image_enabled": True,

    # ── Editor: Features ─────────────────────────────────────────
    "inline_latex_popup_enabled": True,  # Live KaTeX preview while typing
    "markdown_tables_enabled": False,    # Render |...| tables in text blocks
    "slash_commands_enabled": True,      # /code, /table, etc. in text blocks

    # ── Canvas: Tools ────────────────────────────────────────────
    "canvas_select_tool_enabled": True,
    "canvas_text_tool_enabled": False,
    "canvas_image_import_enabled": False,
    "canvas_shape_recognition_enabled": False,
    "canvas_background_patterns_enabled": True,

    # ── Modules ──────────────────────────────────────────────────
    "jbook_enabled": False,
    "pdf_annotation_enabled": False,
    "rag_enabled": True,
}


def load_flags() -> None:
    """Load feature flags from disk. Falls back to empty dict on error."""
    global _flags
    if FLAGS_PATH.exists():
        try:
            _flags = json.loads(FLAGS_PATH.read_text(encoding="utf-8"))
            log.info("flags_loaded", flags=_flags)
        except Exception as e:
            log.warning("flags_load_failed", error=str(e))
            _flags = {}
    else:
        _flags = {}


def write_default_flags() -> None:
    """Write the default flags file if it does not already exist."""
    if FLAGS_PATH.exists():
        return

    from sushi.filesys import atomic_write

    FLAGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(FLAGS_PATH, json.dumps(DEFAULT_FLAGS, indent=2))
    log.info("default_flags_written", path=str(FLAGS_PATH))


def flag(name: str, default: bool | None = None) -> bool:
    """Check whether a feature flag is enabled.

    Lookup order: user overrides (_flags) → DEFAULT_FLAGS → `default` param.
    """
    if name in _flags:
        return bool(_flags[name])
    if name in DEFAULT_FLAGS:
        return bool(DEFAULT_FLAGS[name])
    if default is not None:
        return default
    return False


def get_all_flags() -> dict[str, Any]:
    """Return the merged flag dict: defaults + user overrides.

    This is the payload sent to the frontend via IPC.
    """
    merged = dict(DEFAULT_FLAGS)
    merged.update(_flags)
    return merged

