"""Convert typed Sushi notes into searchable, privacy-safe text blocks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from sushi.domains.knowledge.models import IndexedBlock, IndexedNote
from sushi.domains.notes.models import NoteBlock, NoteFile


def _normalized(value: Any) -> str:
    return " ".join(str(value).split()) if value is not None else ""


def _table_text(data: dict[str, Any]) -> str:
    parts: list[str] = []
    caption = _normalized(data.get("caption"))
    if caption:
        parts.append(caption)
    for column in data.get("columns", []):
        if isinstance(column, dict):
            value = column.get("label", column.get("title", column.get("name")))
        else:
            value = column
        if text := _normalized(value):
            parts.append(text)
    for row in data.get("rows", []):
        values = list(row.values()) if isinstance(row, dict) else row
        if isinstance(values, (list, tuple)):
            parts.extend(text for value in values if (text := _normalized(value)))
    return " ".join(parts)


def block_text(block: NoteBlock) -> str:
    data = block.data if isinstance(block.data, dict) else {}
    kind = block.type.lower()
    if kind == "todo":
        marker = "completed" if data.get("checked", data.get("completed", False)) else "pending"
        return _normalized(f"{marker} {data.get('content', '')}")
    if kind == "code":
        return _normalized(f"{data.get('language', '')} {data.get('code', '')}")
    if kind == "image":
        return _normalized(data.get("caption"))
    if kind == "latex":
        return _normalized(data.get("formula"))
    if kind == "table":
        return _table_text(data)
    return _normalized(data.get("content"))


def extract_note(note: NoteFile, *, path: Path, vault_path: Path) -> IndexedNote:
    blocks: list[IndexedBlock] = []
    note_tags = tuple(_normalized(tag) for tag in note.metadata.tags if _normalized(tag))
    for ordinal, block in enumerate(note.blocks):
        content = block_text(block)
        if not content:
            continue
        tags = note_tags + tuple(
            _normalized(tag) for tag in block.tags if _normalized(tag)
        )
        blocks.append(
            IndexedBlock(
                block_id=block.block_id,
                note_id=note.metadata.note_id,
                note_title=_normalized(note.metadata.title) or "Untitled Note",
                ordinal=ordinal,
                block_type=block.type,
                content=content,
                tags_text=" ".join(tags),
            )
        )
    canonical = json.dumps(note.to_dict(), sort_keys=True, separators=(",", ":"))
    return IndexedNote(
        note_id=note.metadata.note_id,
        note_title=_normalized(note.metadata.title) or "Untitled Note",
        relative_path=path.resolve().relative_to(vault_path.resolve()).as_posix(),
        content_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        modified_at=path.stat().st_mtime,
        blocks=tuple(blocks),
    )
