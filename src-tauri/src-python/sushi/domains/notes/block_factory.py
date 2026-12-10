from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Dict, Type
from pathlib import Path
import structlog

from sushi.domains.notes.plugin_contract import get_block_plugin

if TYPE_CHECKING:
    from sushi.resource_manager import ResourceManager

log = structlog.get_logger(__name__)

class BlockFactory:
    """Base factory for creating block schemas."""

    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        raise NotImplementedError("BlockFactory subclasses must implement create()")

    @classmethod
    def validate(cls, block_data: Dict) -> bool:
        """Validates the structure of the block data."""
        return "block_id" in block_data and "type" in block_data

    @classmethod
    def serialize(cls, block_data: Mapping[str, Any]) -> Dict[str, Any]:
        """Convert an in-memory block mapping to the persisted `.jnote` shape."""
        return dict(block_data)

    @classmethod
    def deserialize(cls, block_data: Mapping[str, Any]) -> Dict[str, Any]:
        """Convert a persisted block mapping to the in-memory block shape."""
        return dict(block_data)

    @classmethod
    def version(cls) -> str:
        return "1.0"

    @classmethod
    def on_delete(cls, block_data: Dict, resource_manager: ResourceManager) -> None:
        """Handles any cleanup logic when a block is deleted."""
        pass


class TextBlock(BlockFactory):
    """Executable Python adapter for the shared ``core.markdown`` entry."""

    DESCRIPTOR = get_block_plugin("core.markdown")

    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        return {
            "block_id": str(uuid.uuid4()),
            "type": cls.DESCRIPTOR.block_type,
            "data": {
                "content": kwargs.get("content", cls.DESCRIPTOR.data_defaults["content"]),
                "format": kwargs.get("format", cls.DESCRIPTOR.data_defaults["format"]),
            },
            "version": cls.version(),
            "tags": [],
            "backlinks": [],
        }

    @classmethod
    def validate(cls, block_data: Dict) -> bool:
        if not super().validate(block_data):
            return False
        if not isinstance(block_data.get("block_id"), str) or not block_data["block_id"]:
            return False
        if block_data.get("type") != cls.DESCRIPTOR.block_type:
            return False
        version = block_data.get("version", cls.version())
        if version != cls.version():
            return False
        data = block_data.get("data")
        if not isinstance(data, Mapping):
            return False
        if not isinstance(block_data.get("tags", []), list):
            return False
        if not isinstance(block_data.get("backlinks", []), list):
            return False
        content = data.get("content", cls.DESCRIPTOR.data_defaults["content"])
        markdown_format = data.get("format", cls.DESCRIPTOR.data_defaults["format"])
        return isinstance(content, str) and markdown_format == "markdown"

    @classmethod
    def serialize(cls, block_data: Mapping[str, Any]) -> Dict[str, Any]:
        normalized = cls.deserialize(block_data)
        if not cls.validate(normalized):
            raise ValueError("invalid core.markdown block")
        return normalized

    @classmethod
    def deserialize(cls, block_data: Mapping[str, Any]) -> Dict[str, Any]:
        data = block_data.get("data", {})
        if not isinstance(data, Mapping):
            raise ValueError("core.markdown data must be an object")
        tags = block_data.get("tags", [])
        backlinks = block_data.get("backlinks", [])
        if not isinstance(tags, list) or not isinstance(backlinks, list):
            raise ValueError("core.markdown tags and backlinks must be arrays")
        normalized_data = dict(data)
        normalized_data.setdefault("content", cls.DESCRIPTOR.data_defaults["content"])
        normalized_data.setdefault("format", cls.DESCRIPTOR.data_defaults["format"])
        raw_version = block_data.get("version", cls.version())
        normalized_version = cls.version() if raw_version == "1" else raw_version
        normalized = {
            "block_id": block_data.get("block_id"),
            "type": block_data.get("type", cls.DESCRIPTOR.block_type),
            "data": normalized_data,
            "version": normalized_version,
            "tags": list(tags),
            "backlinks": list(backlinks),
        }
        if not cls.validate(normalized):
            raise ValueError("invalid core.markdown block")
        return normalized

    @classmethod
    def version(cls) -> str:
        return cls.DESCRIPTOR.version

    @classmethod
    def render_capabilities(cls) -> Dict[str, Dict[str, str | None]]:
        return {
            "full_page": {
                "status": cls.DESCRIPTOR.full_page.status,
                "adapter": cls.DESCRIPTOR.full_page.adapter,
            },
            "small_mode": {
                "status": cls.DESCRIPTOR.small_mode.status,
                "adapter": cls.DESCRIPTOR.small_mode.adapter,
            },
        }


class TodoBlock(BlockFactory):
    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        return {
            "block_id": str(uuid.uuid4()),
            "type": "todo",
            "data": {
                "content": kwargs.get("content", ""),
                "checked": kwargs.get("checked", False),
            }
        }


class CodeBlock(BlockFactory):
    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        return {
            "block_id": str(uuid.uuid4()),
            "type": "code",
            "data": {
                "code": kwargs.get("code", ""),
                "language": kwargs.get("language", "python"),
                "output": "",
            }
        }


class ImageBlock(BlockFactory):
    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        return {
            "block_id": str(uuid.uuid4()),
            "type": "image",
            "data": {
                "src": kwargs.get("src", ""),
                "caption": kwargs.get("caption", ""),
                "alignment": "center",
            }
        }


class LatexBlock(BlockFactory):
    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        return {
            "block_id": str(uuid.uuid4()),
            "type": "latex",
            "data": {
                "formula": kwargs.get("formula", ""),
                "display_mode": True,
            }
        }


class CanvasBlock(BlockFactory):
    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        """
        Canvas blocks require immediate allocation of their `.jcanvas` resource
        on the filesystem so the frontend can immediately mount the WASM canvas.

        Thumbnail is NOT created here — it is written on first blur after the user
        draws something. Until then, thumbnail_ref is null and the frontend shows
        a static placeholder asset.
        """
        block_id = str(uuid.uuid4())

        # Only create the canvas file — ResourceManager is the sole creator
        canvas_res = resource_manager.create_resource(block_id, "canvas", note_dir)

        return {
            "block_id": block_id,
            "type": "canvas",
            "data": {
                "canvas_ref": f"{canvas_res.resource_id}.jcanvas",
                "thumbnail_ref": None,
                "page_size": {
                    "preset": "DEFAULT",
                    "width": 612.4,
                    "height": 320.0,
                },
                "last_viewport": {
                    "offset_x": 0.0,
                    "offset_y": 0.0,
                    "scale": 1.0
                }
            }
        }

    @classmethod
    def on_delete(cls, block_data: Dict, resource_manager: ResourceManager) -> None:
        block_id = block_data.get("block_id")
        if block_id:
            resource_manager.delete_resources_for_block(block_id)


class TableBlock(BlockFactory):
    @classmethod
    def create(cls, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        col1_id = str(uuid.uuid4())
        col2_id = str(uuid.uuid4())
        col3_id = str(uuid.uuid4())

        def empty_cell():
            return {"value": "", "raw": "", "checked": False, "tags": []}

        def empty_row():
            row_id = str(uuid.uuid4())
            return {
                "id": row_id,
                "cells": {
                    col1_id: empty_cell(),
                    col2_id: empty_cell(),
                    col3_id: empty_cell(),
                },
                "height": "comfortable"
            }

        return {
            "block_id": str(uuid.uuid4()),
            "type": "table",
            "data": {
                "columns": [
                    {"id": col1_id, "header": "Item",     "width": 160, "align": "left", "type": "text", "options": []},
                    {"id": col2_id, "header": "Column 2", "width": 120, "align": "left", "type": "text", "options": []},
                    {"id": col3_id, "header": "Column 3", "width": 120, "align": "left", "type": "text", "options": []},
                ],
                "rows": [empty_row(), empty_row()],
                "has_header_row": True,
                "has_header_col": False,
                "stripe_rows": True,
                "row_height": "comfortable",
                "caption": ""
            },
            "version": "1.0",
            "tags": [],
            "backlinks": []
        }

    @classmethod
    def validate(cls, block_data: Dict) -> bool:
        d = block_data.get("data", {})
        return (
            isinstance(d.get("columns"), list) and
            isinstance(d.get("rows"), list)
        )

    @classmethod
    def on_delete(cls, block_data: Dict, resource_manager: ResourceManager) -> None:
        pass  # No resources to clean up — data is inline in the .jnote


class UnifiedBlockFactory:
    """Unified access point for all block creation requests."""

    _FACTORIES: Dict[str, Type[BlockFactory]] = {
        "text": TextBlock,
        "todo": TodoBlock,
        "code": CodeBlock,
        "image": ImageBlock,
        "latex": LatexBlock,
        "canvas": CanvasBlock,
        "table": TableBlock,
    }

    @classmethod
    def build_block(cls, block_type: str, note_id: str, resource_manager: ResourceManager, note_dir: Path, **kwargs) -> Dict:
        factory = cls._FACTORIES.get(block_type)

        if not factory:
            log.warning("unknown_block_type_requested", block_type=block_type)
            factory = TextBlock

        return factory.create(note_id=note_id, resource_manager=resource_manager, note_dir=note_dir, **kwargs)

    @classmethod
    def validate_block(cls, block_data: Dict) -> bool:
        block_type = block_data.get("type", "text")
        factory = cls._FACTORIES.get(block_type, TextBlock)
        return factory.validate(block_data)

    @classmethod
    def serialize_block(cls, block_data: Mapping[str, Any]) -> Dict[str, Any]:
        block_type = block_data.get("type", "text")
        factory = cls._FACTORIES.get(str(block_type))
        if factory is None:
            return dict(block_data)
        return factory.serialize(block_data)

    @classmethod
    def deserialize_block(cls, block_data: Mapping[str, Any]) -> Dict[str, Any]:
        block_type = block_data.get("type", "text")
        factory = cls._FACTORIES.get(str(block_type))
        if factory is None:
            return dict(block_data)
        return factory.deserialize(block_data)

    @classmethod
    def delete_block_resources(cls, block_data: Dict, resource_manager: ResourceManager):
        block_type = block_data.get("type", "text")
        factory = cls._FACTORIES.get(block_type, TextBlock)
        factory.on_delete(block_data, resource_manager)
