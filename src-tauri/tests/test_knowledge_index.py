from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

import pytest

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
    assert block_text(NoteBlock("p", "text", {"content": "  Plain   text  "})) == "Plain text"
    assert block_text(NoteBlock("t", "todo", {"content": "Buy rice", "checked": True})) == "completed Buy rice"
    assert block_text(NoteBlock("c", "code", {"language": "python", "code": "print(1)", "output": "secret"})) == "python print(1)"
    assert block_text(NoteBlock("i", "image", {"caption": "A roll", "url": "data:image/png;base64,secret"})) == "A roll"
    assert block_text(NoteBlock("l", "latex", {"formula": "x ^ 2"})) == "x ^ 2"
    assert block_text(
        NoteBlock(
            "table",
            "table",
            {
                "caption": "Menu",
                "columns": [{"label": "Dish"}, {"title": "Price"}],
                "rows": [{"dish": "Maki", "price": 12}],
            },
        )
    ) == "Menu Dish Price Maki 12"
    assert block_text(NoteBlock("x", "canvas", {"resources": "secret"})) == ""
    assert block_text(NoteBlock("empty", "text", {"content": "  "})) == ""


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


def test_tags_are_searchable_and_duplicate_blocks_are_skipped(tmp_path: Path) -> None:
    _write_note(
        tmp_path / "tagged.jnote",
        note_id="tagged",
        title="Tagged",
        tags=["nori"],
        blocks=[_block("tagged-block", "text", {"content": "ingredient"}, tags=["umami"])],
    )
    _write_note(
        tmp_path / "duplicate.jnote",
        note_id="duplicate",
        title="Duplicate",
        blocks=[
            _block("same-block", "text", {"content": "first"}),
            _block("same-block", "text", {"content": "second"}),
        ],
    )
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")

    stats = index.rebuild()

    assert stats.notes_failed == 1
    assert [hit.block_id for hit in index.search("nori")] == ["tagged-block"]
    assert [hit.block_id for hit in index.search("umami")] == ["tagged-block"]
    index.close()


def test_search_prefers_exact_phrase_then_weighted_title(tmp_path: Path) -> None:
    _write_note(
        tmp_path / "phrase.jnote",
        note_id="phrase",
        title="Recipe",
        blocks=[_block("phrase-block", "text", {"content": "Prepare salmon, rice today"})],
    )
    _write_note(
        tmp_path / "tokens.jnote",
        note_id="tokens",
        title="Salmon cooking with rice",
        blocks=[_block("tokens-block", "text", {"content": "Rice works well with salmon"})],
    )
    _write_note(
        tmp_path / "title.jnote",
        note_id="title",
        title="Wasabi",
        blocks=[_block("title-block", "text", {"content": "Condiment"})],
    )
    _write_note(
        tmp_path / "content.jnote",
        note_id="content",
        title="Condiments",
        blocks=[_block("content-block", "text", {"content": "Wasabi wasabi wasabi"})],
    )
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    index.rebuild()

    assert [hit.block_id for hit in index.search("salmon rice")][:2] == [
        "phrase-block",
        "tokens-block",
    ]
    assert [hit.block_id for hit in index.search("wasabi")][0] == "title-block"
    assert index.search('!!! "" (((') == ()
    index.close()


def test_upsert_reconciles_move_without_reindexing_blocks(tmp_path: Path) -> None:
    original = tmp_path / "original.jnote"
    moved = tmp_path / "folder" / "moved.jnote"
    _write_note(
        original,
        note_id="n1",
        title="Moved note",
        blocks=[_block("b1", "text", {"content": "path sentinel"})],
    )
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    index.rebuild()
    moved.parent.mkdir()
    original.replace(moved)

    stats = index.upsert_note(moved)

    assert (stats.notes_indexed, stats.notes_unchanged, stats.blocks_indexed) == (1, 0, 0)
    index.delete_path(original)
    assert index.status().notes_indexed == 1
    index.delete_path(moved)
    assert index.status().notes_indexed == 0
    index.close()


def test_rebuild_persists_status_and_rolls_back_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "note.jnote"
    database_path = tmp_path / "index.sqlite3"
    _write_note(
        path,
        note_id="n1",
        title="Stable",
        blocks=[_block("b1", "text", {"content": "stable evidence"})],
    )
    index = KnowledgeIndex(tmp_path, database_path)
    index.rebuild()

    def fail_insert(_note) -> None:
        raise sqlite3.DatabaseError("private database detail")

    monkeypatch.setattr(index, "_insert_note", fail_insert)
    with pytest.raises(sqlite3.DatabaseError):
        index.rebuild()

    status = index.status()
    assert status.state == "failed"
    assert "private database detail" not in status.message
    assert [hit.block_id for hit in index.search("stable")] == ["b1"]
    index.close()

    reopened = KnowledgeIndex(tmp_path, database_path)
    assert reopened.status().state == "failed"
    reopened.close()


@pytest.mark.parametrize("kind", ["corrupt", "incompatible"])
def test_invalid_database_is_preserved_and_recreated(tmp_path: Path, kind: str) -> None:
    database_path = tmp_path / "index.sqlite3"
    if kind == "corrupt":
        database_path.write_bytes(b"not a sqlite database")
    else:
        connection = sqlite3.connect(database_path)
        connection.execute("CREATE TABLE index_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute(
            "INSERT INTO index_meta VALUES ('schema_version', '999')"
        )
        connection.commit()
        connection.close()

    index = KnowledgeIndex(tmp_path, database_path)

    status = index.status()
    assert status.state == "not_built"
    assert "reset" in status.message
    assert list(tmp_path.glob("index.sqlite3.recovered-*"))
    index.close()


def test_search_and_update_share_one_thread_safe_connection(tmp_path: Path) -> None:
    path = tmp_path / "note.jnote"
    _write_note(
        path,
        note_id="n1",
        title="Concurrent",
        blocks=[_block("b1", "text", {"content": "alpha"})],
    )
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    index.rebuild()
    errors: list[BaseException] = []
    started = threading.Event()

    def search_repeatedly() -> None:
        started.set()
        try:
            for _ in range(100):
                index.search("alpha beta")
        except BaseException as error:
            errors.append(error)

    thread = threading.Thread(target=search_repeatedly)
    thread.start()
    started.wait(timeout=1)
    for number in range(10):
        _write_note(
            path,
            note_id="n1",
            title="Concurrent",
            blocks=[_block(f"b{number + 2}", "text", {"content": f"beta {number}"})],
        )
        index.upsert_note(path)
        time.sleep(0.001)
    thread.join(timeout=2)

    assert not thread.is_alive()
    assert not errors
    assert index.search("beta")
    index.close()
    index.close()
    with pytest.raises(RuntimeError, match="closed"):
        index.search("beta")


def test_status_reports_building_while_rebuild_is_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "note.jnote"
    _write_note(
        path,
        note_id="n1",
        title="Slow build",
        blocks=[_block("b1", "text", {"content": "evidence"})],
    )
    index = KnowledgeIndex(tmp_path, tmp_path / "index.sqlite3")
    original_load = index._load
    loading = threading.Event()
    release = threading.Event()

    def slow_load(note_path: Path):
        loading.set()
        assert release.wait(timeout=2)
        return original_load(note_path)

    monkeypatch.setattr(index, "_load", slow_load)
    thread = threading.Thread(target=index.rebuild)
    thread.start()
    assert loading.wait(timeout=1)

    assert index.status().state == "building"

    release.set()
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert index.status().state == "ready"
    index.close()
