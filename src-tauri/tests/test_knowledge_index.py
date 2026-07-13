from __future__ import annotations

import json
from pathlib import Path

from sushi.domains.knowledge.extractor import block_text
from sushi.domains.knowledge.index import KnowledgeIndex
from sushi.domains.notes.models import NoteBlock


def _write_note(path: Path, *, note_id: str, title: str, blocks: list[dict], tags=None) -> None:
    path.write_text(
        json.dumps(
            {
                "metadata": {
                    "note_id": note_id,
                    "title": title,
                    "created_at": "2026-01-01T00:00:00Z",
                    "last_modified": "2026-01-01T00:00:00Z",
                    "tags": tags or [],
                },
                "blocks": blocks,
            }
        ),
        encoding="utf-8",
    )


def _block(block_id: str, kind: str, data: dict, tags=None) -> dict:
    return {"block_id": block_id, "type": kind, "data": data, "tags": tags or []}


def test_extracts_supported_text_without_resources_or_outputs() -> None:
    assert block_text(NoteBlock("t", "todo", {"content": "Buy rice", "checked": True})) == "completed Buy rice"
    assert block_text(NoteBlock("c", "code", {"language": "python", "code": "print(1)", "output": "secret"})) == "python print(1)"
    assert block_text(NoteBlock("i", "image", {"caption": "A roll", "url": "data:image/png;base64,secret"})) == "A roll"
    assert block_text(NoteBlock("l", "latex", {"formula": "x ^ 2"})) == "x ^ 2"
    assert block_text(NoteBlock("x", "canvas", {"resources": "secret"})) == ""


def test_rebuild_is_idempotent_and_search_is_scoped(tmp_path: Path) -> None:
    _write_note(
        tmp_path / "one.jnote", note_id="n1", title="Sushi planning",
        tags=["food"], blocks=[_block("b1", "text", {"content": "Prepare salmon rice"})],
    )
    _write_note(
        tmp_path / "two.jnote", note_id="n2", title="Other",
        blocks=[_block("b2", "text", {"content": "Salmon checklist"})],
    )
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    first = index.rebuild()
    second = index.rebuild()

    assert (first.notes_indexed, first.blocks_indexed) == (2, 2)
    assert (second.notes_indexed, second.blocks_indexed) == (2, 2)
    first_order = [hit.block_id for hit in index.search("salmon")]
    assert set(first_order) == {"b1", "b2"}
    assert [hit.block_id for hit in index.search("salmon")] == first_order
    assert [hit.block_id for hit in index.search("sushi")] == ["b1"]
    assert [hit.block_id for hit in index.search("salmon", note_id="n2")] == ["b2"]
    assert index.status().state == "ready"
    index.close()


def test_upsert_replaces_blocks_and_delete_removes_note(tmp_path: Path) -> None:
    path = tmp_path / "note.jnote"
    _write_note(path, note_id="n1", title="Note", blocks=[_block("old", "text", {"content": "alpha"})])
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    index.rebuild()

    _write_note(path, note_id="n1", title="Note", blocks=[_block("new", "text", {"content": "beta"})])
    stats = index.upsert_note(path)
    assert stats.blocks_deleted == 1
    assert not index.search("alpha")
    assert [hit.block_id for hit in index.search("beta")] == ["new"]

    index.delete_path(path)
    assert index.status().notes_indexed == 0
    assert not index.search("beta")
    index.close()


def test_malformed_note_does_not_abort_rebuild(tmp_path: Path) -> None:
    (tmp_path / "broken.jnote").write_text("{", encoding="utf-8")
    _write_note(tmp_path / "good.jnote", note_id="n1", title="Good", blocks=[])
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    stats = index.rebuild()
    assert stats.notes_seen == 2
    assert stats.notes_indexed == 1
    assert stats.notes_failed == 1
    assert index.status().failed_notes == 1
    index.close()
