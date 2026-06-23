"""
Sushi PDF Registry
====================
Maps PDF file paths to stable UUIDs. On first import of a PDF,
a UUID is assigned and stored in pdf_registry.json at the vault root.
Subsequent imports of the same path return the existing UUID.
"""

import json
import uuid
from pathlib import Path
from typing import Optional

import structlog

from sushi.filesys import atomic_write

log = structlog.get_logger(__name__)

REGISTRY_FILENAME = "pdf_registry.json"


def _load_registry(vault_path: Path) -> dict:
    """Load pdf_registry.json from vault root. Returns empty dict on error."""
    registry_path = vault_path / REGISTRY_FILENAME
    if not registry_path.exists():
        return {}
    try:
        return json.loads(registry_path.read_text(encoding="utf-8"))
    except Exception as e:
        log.warning("pdf_registry_load_failed", error=str(e))
        return {}


def _save_registry(vault_path: Path, registry: dict) -> None:
    """Write pdf_registry.json to vault root atomically."""
    registry_path = vault_path / REGISTRY_FILENAME
    atomic_write(registry_path, json.dumps(registry, indent=2))


def get_or_assign_uuid(pdf_path: str, vault_path: Path) -> str:
    """Look up or assign a stable UUID for a PDF file path.
    
    Args:
        pdf_path: Absolute path to the PDF file.
        vault_path: Path to the vault root (where pdf_registry.json lives).
        
    Returns:
        The UUID string associated with this PDF path.
    """
    abs_path = str(Path(pdf_path).resolve())
    registry = _load_registry(vault_path)

    if abs_path in registry:
        log.debug("pdf_uuid_found", pdf_path=abs_path, pdf_uuid=registry[abs_path])
        return registry[abs_path]

    # Assign new UUID
    new_uuid = str(uuid.uuid4())
    registry[abs_path] = new_uuid
    _save_registry(vault_path, registry)
    log.info("pdf_uuid_assigned", pdf_path=abs_path, pdf_uuid=new_uuid)
    return new_uuid


def get_uuid(pdf_path: str, vault_path: Path) -> Optional[str]:
    """Read-only lookup of the UUID for a PDF file path.
    
    Returns:
        The UUID string if found, None otherwise.
    """
    abs_path = str(Path(pdf_path).resolve())
    registry = _load_registry(vault_path)
    return registry.get(abs_path)
