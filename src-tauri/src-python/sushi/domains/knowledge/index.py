"""Transactional SQLite FTS5 index backed only by local note content."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from sushi.domains.knowledge.extractor import extract_note
from sushi.domains.knowledge.models import IndexStats, IndexStatus, IndexedNote, KnowledgeHit
from sushi.domains.notes.models import NoteFile

_TERM = re.compile(r"[^\W_]+", re.UNICODE)


class KnowledgeIndex:
    """Own a versioned local index without graph or embedding state."""

    def __init__(self, vault_path: Path, database_path: Path | None = None) -> None:
        self._vault_path = vault_path.resolve()
        self._database_path = database_path or self._vault_path / ".sushi" / "knowledge-v1.sqlite3"
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self._database_path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._lock = threading.RLock()
        self._failed_notes = 0
        self._create_schema()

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

    def _load(self, path: Path) -> IndexedNote:
        raw = json.loads(path.read_text(encoding="utf-8"))
        note = NoteFile.from_dict(raw, str(path))
        if note is None:
            raise ValueError(f"Invalid note: {path.name}")
        return extract_note(note, path=path, vault_path=self._vault_path)

    def rebuild(self) -> IndexStats:
        started = time.perf_counter()
        paths = sorted(self._vault_path.rglob("*.jnote"))
        parsed: list[IndexedNote] = []
        failed = 0
        for path in paths:
            try:
                parsed.append(self._load(path))
            except (OSError, ValueError, json.JSONDecodeError):
                failed += 1
        with self._lock, self._connection:
            previous_blocks = self._connection.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
            self._connection.execute("DELETE FROM blocks_fts")
            self._connection.execute("DELETE FROM notes")
            for note in parsed:
                self._insert_note(note)
            rebuilt_at = datetime.now(timezone.utc).isoformat()
            self._connection.execute(
                "INSERT OR REPLACE INTO index_meta(key, value) VALUES ('last_rebuilt_at', ?)",
                (rebuilt_at,),
            )
        self._failed_notes = failed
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
            old = self._connection.execute(
                "SELECT content_hash FROM notes WHERE note_id = ?", (note.note_id,)
            ).fetchone()
            if old and old[0] == note.content_hash:
                unchanged = 1
                deleted = 0
            else:
                unchanged = 0
                deleted = self._delete_note(note.note_id)
                self._insert_note(note)
        return IndexStats(1, 1 - unchanged, unchanged, 0, len(note.blocks) if not unchanged else 0,
                          deleted, (time.perf_counter() - started) * 1000)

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
            row = self._connection.execute(
                "SELECT note_id FROM notes WHERE relative_path = ?", (relative,)
            ).fetchone()
            if row:
                self._delete_note(row[0])

    def search(self, query: str, *, limit: int = 8, note_id: str | None = None) -> tuple[KnowledgeHit, ...]:
        terms = _TERM.findall(query.casefold())[:16]
        if not terms or limit < 1:
            return ()
        match = " OR ".join(f'"{term.replace(chr(34), chr(34) * 2)}"' for term in terms)
        where = "blocks_fts MATCH ?"
        params: list[object] = [match]
        if note_id is not None:
            where += " AND f.note_id = ?"
            params.append(note_id)
        params.append(limit)
        rows = self._connection.execute(
            f"""
            SELECT f.block_id, f.note_id, f.note_title, b.block_type, b.content,
                   bm25(blocks_fts, 0.0, 0.0, 8.0, 1.0, 4.0) AS score
            FROM blocks_fts AS f
            JOIN blocks AS b ON b.block_id = f.block_id
            WHERE {where}
            ORDER BY score ASC, f.note_title COLLATE NOCASE, b.ordinal, f.block_id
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

    def status(self) -> IndexStatus:
        with self._lock:
            notes = self._connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            blocks = self._connection.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
            row = self._connection.execute(
                "SELECT value FROM index_meta WHERE key = 'last_rebuilt_at'"
            ).fetchone()
        return IndexStatus(
            state="ready" if row else "not_built", notes_indexed=notes,
            blocks_indexed=blocks, failed_notes=self._failed_notes,
            last_rebuilt_at=row[0] if row else None,
            message="Local search index is ready" if row else "Local search index has not been built",
        )

    def close(self) -> None:
        with self._lock:
            self._connection.close()
