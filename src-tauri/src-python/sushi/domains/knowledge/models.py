"""Contracts for the local lexical knowledge index."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IndexedBlock:
    block_id: str
    note_id: str
    note_title: str
    ordinal: int
    block_type: str
    content: str
    tags_text: str


@dataclass(frozen=True, slots=True)
class IndexedNote:
    note_id: str
    note_title: str
    relative_path: str
    content_hash: str
    modified_at: float
    blocks: tuple[IndexedBlock, ...]


@dataclass(frozen=True, slots=True)
class KnowledgeHit:
    block_id: str
    note_id: str
    note_title: str
    block_type: str
    content: str
    rank: int
    relevance_score: float


@dataclass(frozen=True, slots=True)
class IndexStats:
    notes_seen: int
    notes_indexed: int
    notes_unchanged: int
    notes_failed: int
    blocks_indexed: int
    blocks_deleted: int
    duration_ms: float


@dataclass(frozen=True, slots=True)
class IndexStatus:
    state: str
    notes_indexed: int
    blocks_indexed: int
    failed_notes: int
    last_rebuilt_at: str | None
    message: str
