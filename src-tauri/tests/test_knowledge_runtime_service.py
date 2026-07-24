from __future__ import annotations

import json
from pathlib import Path
import sys
from types import SimpleNamespace


class _StubLogger:
    def debug(self, *args, **kwargs):
        return None

    def info(self, *args, **kwargs):
        return None

    def warning(self, *args, **kwargs):
        return None

    def error(self, *args, **kwargs):
        return None


sys.modules.setdefault(
    "structlog",
    SimpleNamespace(get_logger=lambda *args, **kwargs: _StubLogger()),
)

from sushi.application.chat.runtime_service import KnowledgeRuntimeService
from sushi.domains.vault.service import VaultService


def _write_note(path: Path, *, note_id: str, title: str, blocks: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "metadata": {
                    "note_id": note_id,
                    "title": title,
                    "created_at": "2026-01-01T00:00:00Z",
                    "last_modified": "2026-01-01T00:00:00Z",
                    "tags": [],
                    "last_known_path": str(path.resolve()),
                },
                "blocks": blocks,
            }
        ),
        encoding="utf-8",
    )


def _block(block_id: str, content: str) -> dict:
    return {
        "block_id": block_id,
        "type": "text",
        "data": {"content": content},
        "tags": [],
    }


def _config_dir(root: Path) -> Path:
    config_dir = root / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "rag_config.json").write_text("{}", encoding="utf-8")
    return config_dir


def test_runtime_start_is_restart_idempotent(tmp_path: Path) -> None:
    _write_note(
        tmp_path / "alpha.jnote",
        note_id="note-1",
        title="Alpha",
        blocks=[_block("block-1", "salmon evidence")],
    )
    database_path = tmp_path / ".sushi" / "knowledge-test.sqlite3"

    first = KnowledgeRuntimeService(
        vault_path=tmp_path,
        config_dir=_config_dir(tmp_path),
        database_path=database_path,
    )
    first.start()
    first.stop()

    second = KnowledgeRuntimeService(
        vault_path=tmp_path,
        config_dir=_config_dir(tmp_path / "restart"),
        database_path=database_path,
    )
    second.start()

    assert [hit.block_id for hit in second.index.search("salmon")] == ["block-1"]
    assert second.status().notes_indexed == 1
    second.stop()


def test_vault_service_syncs_runtime_for_app_and_external_changes(tmp_path: Path) -> None:
    runtime = KnowledgeRuntimeService(
        vault_path=tmp_path,
        config_dir=_config_dir(tmp_path),
        database_path=tmp_path / ".sushi" / "knowledge-test.sqlite3",
    )
    runtime.start()
    service = VaultService(tmp_path)
    service.add_note_event_listener(runtime.handle_note_event)

    created = service.create_note("Lifecycle note")
    assert created is not None
    assert runtime.status().notes_indexed == 1

    active = service.get_or_open_note(created.note_id)
    assert active is not None
    assert active.update_content(
        "Lifecycle note",
        [{"blockId": "block-1", "type": "text", "data": {"content": "salmon rice"}}],
    )
    active._save_to_disk()
    assert [hit.block_id for hit in runtime.index.search("salmon")] == ["block-1"]

    note_path = Path(active.note_obj.metadata.last_known_path)
    _write_note(
        note_path,
        note_id=created.note_id,
        title="Lifecycle note",
        blocks=[_block("block-2", "tuna rice")],
    )
    service._saving_note_ids.clear()
    active._last_save_mtime = None
    service.on_file_event(str(note_path), note_path.stat().st_mtime)
    assert [hit.block_id for hit in runtime.index.search("tuna")] == ["block-2"]
    assert not runtime.index.search("salmon")

    assert service.rename_note_by_id(created.note_id, "Renamed lifecycle note")
    assert [hit.block_id for hit in runtime.index.search("tuna")] == ["block-2"]

    moved_dir = tmp_path / "archive"
    moved_dir.mkdir()
    assert service.move_note_by_id(created.note_id, str(moved_dir))
    assert [hit.block_id for hit in runtime.index.search("tuna")] == ["block-2"]

    assert service.delete_note_by_id(created.note_id)
    assert runtime.index.search("tuna") == ()

    runtime.stop()


def test_vault_service_rescans_runtime_for_directory_moves_and_rescan_sentinel(
    tmp_path: Path,
) -> None:
    nested = tmp_path / "nested"
    original = nested / "dir-note.jnote"
    _write_note(
        original,
        note_id="dir-note",
        title="Dir Note",
        blocks=[_block("block-1", "wasabi evidence")],
    )

    runtime = KnowledgeRuntimeService(
        vault_path=tmp_path,
        config_dir=_config_dir(tmp_path),
        database_path=tmp_path / ".sushi" / "knowledge-test.sqlite3",
    )
    runtime.start()
    service = VaultService(tmp_path)
    service.add_note_event_listener(runtime.handle_note_event)

    renamed = tmp_path / "renamed"
    nested.rename(renamed)
    service.on_file_event(str(renamed), -1.0)
    assert [hit.block_id for hit in runtime.index.search("wasabi")] == ["block-1"]

    updated = renamed / "dir-note.jnote"
    _write_note(
        updated,
        note_id="dir-note",
        title="Dir Note",
        blocks=[_block("block-1", "matcha evidence")],
    )
    service.on_file_event("__RESCAN__", 0.0)
    assert [hit.block_id for hit in runtime.index.search("matcha")] == ["block-1"]
    assert runtime.index.search("wasabi") == ()

    runtime.stop()
