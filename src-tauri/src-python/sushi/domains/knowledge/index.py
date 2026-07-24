"""Transactional SQLite FTS5 index backed only by local note content."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Final

from sushi.domains.knowledge.extractor import extract_note
from sushi.domains.knowledge.models import IndexStats, IndexStatus, IndexedNote, KnowledgeHit
from sushi.domains.notes.models import NoteFile

_TERM = re.compile(r"[^\W_]+", re.UNICODE)
_SCHEMA_VERSION: Final = "1"
_DEFAULT_STATUS_MESSAGE: Final = "Local search index has not been built"


class _IncompatibleSchemaError(RuntimeError):
    """Signal that a derived index must be recreated with the current schema."""


class KnowledgeIndex:
    """Own a versioned local index without graph or embedding state."""

    def __init__(self, vault_path: Path, database_path: Path | None = None) -> None:
        self._vault_path = vault_path.resolve()
        self._database_path = database_path or self._vault_path / ".sushi" / "knowledge-v1.sqlite3"
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._closed = False
        try:
            self._connection = self._connect()
            self._create_schema()
        except _IncompatibleSchemaError:
            self._recover_database()
        except sqlite3.DatabaseError as error:
            recoverable_codes = {
                getattr(sqlite3, "SQLITE_CORRUPT", 11),
                getattr(sqlite3, "SQLITE_NOTADB", 26),
            }
            if getattr(error, "sqlite_errorcode", None) not in recoverable_codes:
                raise
            self._recover_database()
        self._status_snapshot = self._read_status_unlocked()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _create_schema(self) -> None:
        with self._connection:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS index_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notes (
                    note_id TEXT PRIMARY KEY,
                    relative_path TEXT NOT NULL UNIQUE,
                    note_title TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    modified_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS blocks (
                    block_id TEXT PRIMARY KEY,
                    note_id TEXT NOT NULL REFERENCES notes(note_id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,
                    block_type TEXT NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_blocks_note_ordinal
                    ON blocks(note_id, ordinal);
                CREATE VIRTUAL TABLE IF NOT EXISTS blocks_fts USING fts5(
                    block_id UNINDEXED,
                    note_id UNINDEXED,
                    note_title,
                    content,
                    tags_text,
                    tokenize='porter unicode61'
                );
                """
            )
            version = self._meta("schema_version")
            if version is not None and version != _SCHEMA_VERSION:
                raise _IncompatibleSchemaError(
                    f"Unsupported knowledge index schema version: {version}"
                )
            self._set_meta("schema_version", _SCHEMA_VERSION)
            if self._meta("index_state") is None:
                self._set_meta("index_state", "not_built")
                self._set_meta("status_message", _DEFAULT_STATUS_MESSAGE)
                self._set_meta("failed_notes", "0")
            elif self._meta("index_state") == "building":
                self._set_status(
                    "failed",
                    "The previous local search index build was interrupted",
                )

    def _recover_database(self) -> None:
        try:
            self._connection.close()
        except (AttributeError, sqlite3.Error):
            pass
        recovered_path = self._database_path.with_name(
            f"{self._database_path.name}.recovered-{time.time_ns()}"
        )
        if self._database_path.exists():
            self._database_path.replace(recovered_path)
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{self._database_path}{suffix}")
            if sidecar.exists():
                sidecar.replace(Path(f"{recovered_path}{suffix}"))
        self._connection = self._connect()
        self._create_schema()
        with self._connection:
            self._set_meta(
                "status_message",
                "Local search index was reset after incompatible or corrupt data",
            )

    def _meta(self, key: str) -> str | None:
        row = self._connection.execute(
            "SELECT value FROM index_meta WHERE key = ?", (key,)
        ).fetchone()
        return str(row[0]) if row else None

    def _set_meta(self, key: str, value: str) -> None:
        self._connection.execute(
            "INSERT OR REPLACE INTO index_meta(key, value) VALUES (?, ?)",
            (key, value),
        )

    def _set_status(self, state: str, message: str, *, failed_notes: int | None = None) -> None:
        self._set_meta("index_state", state)
        self._set_meta("status_message", message)
        if failed_notes is not None:
            self._set_meta("failed_notes", str(failed_notes))

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("Knowledge index is closed")

    def _load(self, path: Path) -> IndexedNote:
        raw = json.loads(path.read_text(encoding="utf-8"))
        note = NoteFile.from_dict(raw, str(path))
        if note is None:
            raise ValueError(f"Invalid note: {path.name}")
        return extract_note(note, path=path, vault_path=self._vault_path)

    def rebuild(self) -> IndexStats:
        started = time.perf_counter()
        with self._lock:
            self._ensure_open()
            with self._connection:
                self._set_status("building", "Building local search index")
            self._status_snapshot = self._read_status_unlocked()
            try:
                paths = sorted(self._vault_path.rglob("*.jnote"))
                parsed: list[IndexedNote] = []
                failed = 0
                note_ids: set[str] = set()
                relative_paths: set[str] = set()
                block_ids: set[str] = set()
                for path in paths:
                    try:
                        note = self._load(path)
                        note_block_ids = {block.block_id for block in note.blocks}
                        if (
                            not note.note_id
                            or note.note_id in note_ids
                            or note.relative_path in relative_paths
                            or len(note_block_ids) != len(note.blocks)
                            or not block_ids.isdisjoint(note_block_ids)
                        ):
                            raise ValueError("Duplicate or empty note/block identifier")
                        parsed.append(note)
                        note_ids.add(note.note_id)
                        relative_paths.add(note.relative_path)
                        block_ids.update(note_block_ids)
                    except (OSError, ValueError, json.JSONDecodeError):
                        failed += 1
                with self._connection:
                    previous_blocks = self._connection.execute(
                        "SELECT COUNT(*) FROM blocks"
                    ).fetchone()[0]
                    self._connection.execute("DELETE FROM blocks_fts")
                    self._connection.execute("DELETE FROM notes")
                    for note in parsed:
                        self._insert_note(note)
                    rebuilt_at = datetime.now(timezone.utc).isoformat()
                    self._set_meta("last_rebuilt_at", rebuilt_at)
                    message = "Local search index is ready"
                    if failed:
                        message += f" ({failed} note{'s' if failed != 1 else ''} skipped)"
                    self._set_status("ready", message, failed_notes=failed)
                self._status_snapshot = self._read_status_unlocked()
            except Exception:
                with self._connection:
                    self._set_status(
                        "failed",
                        "Local search index build failed; the previous index is still available",
                    )
                self._status_snapshot = self._read_status_unlocked()
                raise
        return IndexStats(
            notes_seen=len(paths),
            notes_indexed=len(parsed),
            notes_unchanged=0,
            notes_failed=failed,
            blocks_indexed=sum(len(note.blocks) for note in parsed),
            blocks_deleted=previous_blocks,
            duration_ms=(time.perf_counter() - started) * 1000,
        )

    def _insert_note(self, note: IndexedNote) -> None:
        self._connection.execute(
            "INSERT INTO notes VALUES (?, ?, ?, ?, ?)",
            (note.note_id, note.relative_path, note.note_title, note.content_hash, note.modified_at),
        )
        for block in note.blocks:
            self._connection.execute(
                "INSERT INTO blocks VALUES (?, ?, ?, ?, ?)",
                (block.block_id, block.note_id, block.ordinal, block.block_type, block.content),
            )
            self._connection.execute(
                "INSERT INTO blocks_fts VALUES (?, ?, ?, ?, ?)",
                (block.block_id, block.note_id, block.note_title, block.content, block.tags_text),
            )

    def upsert_note(self, path: Path) -> IndexStats:
        started = time.perf_counter()
        note = self._load(path)
        with self._lock, self._connection:
            self._ensure_open()
            old = self._connection.execute(
                "SELECT content_hash, relative_path, modified_at FROM notes WHERE note_id = ?",
                (note.note_id,),
            ).fetchone()
            if (
                old
                and old["content_hash"] == note.content_hash
                and old["relative_path"] == note.relative_path
            ):
                if old["modified_at"] != note.modified_at:
                    self._connection.execute(
                        "UPDATE notes SET modified_at = ? WHERE note_id = ?",
                        (note.modified_at, note.note_id),
                    )
                unchanged = 1
                deleted = 0
                indexed = 0
                blocks_indexed = 0
            elif old and old["content_hash"] == note.content_hash:
                self._connection.execute(
                    "UPDATE notes SET relative_path = ?, modified_at = ? WHERE note_id = ?",
                    (note.relative_path, note.modified_at, note.note_id),
                )
                unchanged = 0
                deleted = 0
                indexed = 1
                blocks_indexed = 0
            else:
                unchanged = 0
                deleted = self._delete_note(note.note_id)
                self._insert_note(note)
                indexed = 1
                blocks_indexed = len(note.blocks)
        return IndexStats(
            1,
            indexed,
            unchanged,
            0,
            blocks_indexed,
            deleted,
            (time.perf_counter() - started) * 1000,
        )

    def _delete_note(self, note_id: str) -> int:
        count = self._connection.execute(
            "SELECT COUNT(*) FROM blocks WHERE note_id = ?", (note_id,)
        ).fetchone()[0]
        self._connection.execute("DELETE FROM blocks_fts WHERE note_id = ?", (note_id,))
        self._connection.execute("DELETE FROM notes WHERE note_id = ?", (note_id,))
        return count

    def delete_path(self, path: Path) -> None:
        relative = path.resolve().relative_to(self._vault_path).as_posix()
        with self._lock, self._connection:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT note_id FROM notes WHERE relative_path = ?", (relative,)
            ).fetchone()
            if row:
                self._delete_note(row[0])

    def search(self, query: str, *, limit: int = 8, note_id: str | None = None) -> tuple[KnowledgeHit, ...]:
        terms = _TERM.findall(query.casefold())[:16]
        if not terms or limit < 1:
            return ()
        match = " OR ".join(f'"{term}"' for term in terms)
        phrase_match = f'"{" ".join(terms)}"'
        where = "blocks_fts MATCH ?"
        params: list[object] = [phrase_match, match]
        if note_id is not None:
            where += " AND f.note_id = ?"
            params.append(note_id)
        params.append(limit)
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                f"""
                SELECT f.block_id, f.note_id, f.note_title, b.block_type, b.content,
                       CASE WHEN f.rowid IN (
                           SELECT rowid FROM blocks_fts WHERE blocks_fts MATCH ?
                       ) THEN 0 ELSE 1 END AS phrase_rank,
                       bm25(blocks_fts, 0.0, 0.0, 8.0, 1.0, 4.0) AS score
                FROM blocks_fts AS f
                JOIN blocks AS b ON b.block_id = f.block_id
                WHERE {where}
                ORDER BY phrase_rank, score ASC, f.note_title COLLATE NOCASE,
                         b.ordinal, f.block_id
                LIMIT ?
                """,
                params,
            ).fetchall()
        return tuple(
            KnowledgeHit(
                block_id=row["block_id"], note_id=row["note_id"], note_title=row["note_title"],
                block_type=row["block_type"], content=row["content"], rank=rank,
                relevance_score=round(1.0 / (1.0 + abs(float(row["score"]))), 6),
            )
            for rank, row in enumerate(rows, start=1)
        )

    def _read_status_unlocked(self) -> IndexStatus:
        notes = self._connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        blocks = self._connection.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
        state = self._meta("index_state") or "not_built"
        failed_notes = int(self._meta("failed_notes") or 0)
        rebuilt_at = self._meta("last_rebuilt_at")
        message = self._meta("status_message") or _DEFAULT_STATUS_MESSAGE
        return IndexStatus(
            state=state,
            notes_indexed=notes,
            blocks_indexed=blocks,
            failed_notes=failed_notes,
            last_rebuilt_at=rebuilt_at,
            message=message,
        )

    def status(self) -> IndexStatus:
        if not self._lock.acquire(blocking=False):
            return self._status_snapshot
        try:
            self._ensure_open()
            self._status_snapshot = self._read_status_unlocked()
            return self._status_snapshot
        finally:
            self._lock.release()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._connection.close()
            self._closed = True
