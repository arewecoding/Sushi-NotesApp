# Engineering Specification: The `.vdp` Single-File Note Format

**Status:** Baseline v1.0  
**Application:** Sushi (PyTauri + Rust + SvelteKit)  
**Storage Engine:** SQLite 3  

---

## 1. Overview & Design Philosophy

In **Sushi**, every note is stored on disk as an independent, self-contained `.vdp` file inside the user's `vault/` directory. 

Instead of storing a note as a loose JSON file alongside an external `media/` folder, a `.vdp` file is a **standard SQLite 3 database file** with a custom `.vdp` extension. 

### Core Guarantees
1. **100% Single-File Portability:** A `.vdp` file contains the note's metadata, structured blocks, Class Notes Mode raw message history, provenance mappings, and binary media attachments (`BLOB`s) inside one file. If a user copies `lecture_01.vdp` and shares it, every image, link, and block travels with it.
2. **Zero Compression Overhead:** Unlike `.zip` containers, reading or updating a single block or adding an image modifies only the target 4KB SQLite pages in-place without rewriting or re-compressing the rest of the file.
3. **Universal Inspectability:** Any developer, plugin, or standard SQLite viewer (e.g., DB Browser for SQLite, VS Code SQLite extensions, or Python's built-in `sqlite3` library) can open a `.vdp` file directly to inspect its tables and contents.
4. **Simplicity First (Open-on-Use):** Connections are opened directly when a note is read or edited and closed when done. No complex connection pooling or custom binary parsing is required.

---

## 2. Filesystem Layout & Two-Tier Architecture

In accordance with the `SushiPaths` directory contract, storage is split into two distinct tiers:

```text
ZONE A: PORTABLE USER VAULT (%APPDATA%\Sushi\vault)
vault/
├── linear_algebra.vdp       # Self-contained SQLite database for Note 1
├── thermodynamics.vdp       # Self-contained SQLite database for Note 2
└── subfolder/
    └── project_ideas.vdp    # Self-contained SQLite database for Note 3

ZONE B: DISPOSABLE LOCAL CACHE (%LOCALAPPDATA%\Sushi\Cache)
Cache/
└── index_cache.db           # Global SQLite index (Metadata, FTS5 BM25 search, Graph edges)

```

* **Tier 1: Individual `.vdp` Files (Source of Truth):** Each `.vdp` file holds the complete data for a single note.
* **Tier 2: `index_cache.db` (Global Search & Graph Cache):** Because cross-note BM25 search (`FTS5`) and $A^*$ graph traversal require querying across all notes simultaneously, `index_cache.db` stores a lightweight copy of note metadata, outbound links, and block text. It never stores heavy media blobs and can be deleted and rebuilt from the `vault/` folder at any time.

---

## 3. Connection & PRAGMA Configuration for `.vdp` Files

Whenever the Python backend creates or opens a `.vdp` file, it must apply the following SQLite `PRAGMA` settings immediately after connecting:

```sql
PRAGMA application_id = 0x53555348; -- ASCII for "SUSH" (identifies file as a Sushi VDP file)
PRAGMA user_version = 1;            -- Schema version v1
PRAGMA foreign_keys = ON;           -- Enforce cascade deletes between blocks, sources, and assets
PRAGMA journal_mode = TRUNCATE;     -- CRITICAL: Prevents sidecar -wal/-shm files in the user's folder
PRAGMA synchronous = NORMAL;        -- Fast, safe disk flushes

```

### Why `journal_mode = TRUNCATE` instead of `WAL` for `.vdp` files?

While `WAL` mode is used for the global `index_cache.db`, using `WAL` on individual `.vdp` files creates temporary `.vdp-wal` and `.vdp-shm` files next to the note in Windows Explorer. If a user copies `note.vdp` while it is open in `WAL` mode, uncommitted changes sitting in `.vdp-wal` would be left behind. `TRUNCATE` writes every `conn.commit()` directly into the `.vdp` file immediately, keeping the folder clean and guaranteeing the file is always safe to copy.

---

## 4. Internal `.vdp` Database Schema (DDL)

Every `.vdp` file contains **5 core tables**:

1. `note_meta`: Single-row table holding note-level properties, tags, and content hash.
2. `blocks`: The ordered, structured blocks that make up the note body in the editor.
3. `assets`: Embedded binary files (images, whiteboard photos, slides, audio) stored as raw `BLOB`s.
4. `raw_messages`: Append-only stream log for Class Notes Mode inputs.
5. `block_sources`: Many-to-many junction table mapping which `raw_messages` generated which `blocks`.

### Complete SQL Schema for `.vdp` Initialization

```sql
-- 1. NOTE METADATA (Enforced as a single-row table via CHECK (singleton = 1))
CREATE TABLE IF NOT EXISTS note_meta (
    singleton       INTEGER PRIMARY KEY CHECK (singleton = 1) DEFAULT 1,
    note_id         TEXT NOT NULL,              -- UUIDv4 uniquely identifying this note
    title           TEXT NOT NULL DEFAULT 'Untitled',
    created_at      INTEGER NOT NULL,           -- Unix epoch timestamp (milliseconds)
    updated_at      INTEGER NOT NULL,           -- Unix epoch timestamp (milliseconds)
    content_hash    TEXT NOT NULL,              -- SHA-256 hash of note state for change detection
    tags_json       TEXT NOT NULL DEFAULT '[]', -- JSON array of string tags, e.g. ["math", "exam"]
    links_json      TEXT NOT NULL DEFAULT '[]', -- JSON array of outbound target note_ids/titles
    properties_json TEXT NOT NULL DEFAULT '{}'  -- Extensible key-value JSON for plugins/frontmatter
);

-- 2. STRUCTURED BLOCKS (The primary note canvas)
CREATE TABLE IF NOT EXISTS blocks (
    block_id        TEXT PRIMARY KEY,           -- UUIDv4 for the block
    parent_block_id TEXT,                       -- Nullable; supports nested indentation if needed
    type            TEXT NOT NULL,              -- e.g. 'paragraph', 'heading', 'math', 'callout', 'image'
    content         TEXT NOT NULL DEFAULT '',   -- Markdown / LaTeX text content of the block
    props_json      TEXT NOT NULL DEFAULT '{}', -- Block-specific data (e.g. {"level": 2, "asset_id": "..."})
    comments_json   TEXT NOT NULL DEFAULT '[]', -- Inline user comments/annotations pinned to this block
    sort_order      REAL NOT NULL,              -- Fractional indexing (e.g. 1.0, 2.0, 1.5) for fast reordering
    created_at      INTEGER NOT NULL,
    updated_at      INTEGER NOT NULL,
    FOREIGN KEY (parent_block_id) REFERENCES blocks(block_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_blocks_sort ON blocks(sort_order);

-- 3. BINARY ASSETS (Embedded media files - replaces external media/ folder)
CREATE TABLE IF NOT EXISTS assets (
    asset_id        TEXT PRIMARY KEY,           -- UUIDv4 or SHA-256 hash of the binary data
    filename        TEXT NOT NULL,              -- Original filename, e.g. "whiteboard_01.png"
    mime_type       TEXT NOT NULL,              -- e.g. "image/png", "image/webp", "application/pdf"
    size_bytes      INTEGER NOT NULL,           -- Exact byte size of data
    sha256          TEXT NOT NULL,              -- For deduplicating identical pasted images within the note
    data            BLOB NOT NULL,              -- Raw binary bytes (NO Base64 bloat)
    created_at      INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_assets_sha256 ON assets(sha256);

-- 4. CLASS NOTES MODE: RAW STREAM LOG
CREATE TABLE IF NOT EXISTS raw_messages (
    message_id      TEXT PRIMARY KEY,           -- UUIDv4
    role            TEXT NOT NULL DEFAULT 'user', -- 'user' or 'agent'
    text_content    TEXT NOT NULL DEFAULT '',   -- Shorthand text typed by user
    asset_id        TEXT,                       -- Optional reference to an uploaded photo in `assets`
    status          TEXT NOT NULL DEFAULT 'processed', -- 'pending', 'processed', 'error'
    created_at      INTEGER NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_messages_created ON raw_messages(created_at);

-- 5. CLASS NOTES MODE: PROVENANCE MAPPING
CREATE TABLE IF NOT EXISTS block_sources (
    block_id        TEXT NOT NULL,
    message_id      TEXT NOT NULL,
    PRIMARY KEY (block_id, message_id),
    FOREIGN KEY (block_id) REFERENCES blocks(block_id) ON DELETE CASCADE,
    FOREIGN KEY (message_id) REFERENCES raw_messages(message_id) ON DELETE CASCADE
);

```

---

## 5. How Media & Links Work Inside a `.vdp` File

### Referencing Embedded Images

* **Old Way (External Files):** A block pointed to a filesystem path like `"media/slide_01.png"`.
* **New `.vdp` Way:**
    1. When a user pastes or drops an image into a note, the backend computes its `sha256` hash.
    2. If that `sha256` already exists in the `assets` table of that `.vdp` file, reuse the existing `asset_id`. Otherwise, insert the raw binary bytes (`BLOB`) into the `assets` table.
    3. Inside the `blocks` table, an image block stores `{"asset_id": "ast_98f2a..."}` in `props_json` (or `vdp://asset/ast_98f2a...` in markdown).
    4. When the Svelte frontend renders the note, it first loads `note_meta` and `blocks` (which takes `<1ms` because SQLite ignores the `assets` table). Then, for each visible image block, Svelte fetches the binary bytes by `asset_id` from the backend.



### Referencing Other Notes (Cross-Note Links)

* Cross-note links are stored by **target `note_id` (UUID)** (e.g., `[[note_id|Display Title]]`), never by hardcoding an absolute OS path like `C:\Users\...\other.vdp`.
* Whenever a note is saved, the backend extracts all outbound link targets from `blocks` and writes them as a JSON array into `note_meta.links_json`. This allows the startup indexer to build the entire $A^*$ graph just by reading `note_meta` without parsing every block on boot.

---

## 6. Global Cache Database Schema (`index_cache.db`)

Located in `%LOCALAPPDATA%\Sushi\Cache\index_cache.db`, this database powers the sidebar tree, instant BM25 (`FTS5`) keyword search, and $A^*$ GraphRAG across all `.vdp` files in the vault.

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

-- 1. TRACKED VDP FILES & METADATA
CREATE TABLE IF NOT EXISTS indexed_notes (
    note_id         TEXT PRIMARY KEY,
    file_path       TEXT NOT NULL UNIQUE,       -- Relative path inside vault/, e.g. "math/linear_algebra.vdp"
    mtime_ns        INTEGER NOT NULL,           -- OS file modification timestamp (nanoseconds)
    content_hash    TEXT NOT NULL,              -- Mirrors note_meta.content_hash from the .vdp file
    title           TEXT NOT NULL,
    tags_json       TEXT NOT NULL,
    updated_at      INTEGER NOT NULL
);

-- 2. GRAPH EDGES (For A* Graph Traversal & Backlinks)
CREATE TABLE IF NOT EXISTS graph_edges (
    source_note_id  TEXT NOT NULL,
    target_note_id  TEXT NOT NULL,
    PRIMARY KEY (source_note_id, target_note_id),
    FOREIGN KEY (source_note_id) REFERENCES indexed_notes(note_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_graph_target ON graph_edges(target_note_id);

-- 3. GLOBAL BM25 FULL-TEXT SEARCH (FTS5)
CREATE VIRTUAL TABLE IF NOT EXISTS fts_blocks USING fts5(
    note_id UNINDEXED,
    block_id UNINDEXED,
    title,
    content,
    tokenize = 'porter unicode61'
);

```

---

## 7. Core Lifecycle Workflows

### Workflow A: App Startup & Indexing

1. **Scan Vault Directory:** Recursively scan `sushi_paths.vault_dir` for all `*.vdp` files using `os.scandir()`.
2. **Diff Against `index_cache.db`:**
    * Compare each file's relative path and `stat().st_mtime_ns` against the `indexed_notes` table in `index_cache.db`.
    * **Unchanged files (`mtime_ns` matches):** Skip completely. Do not open a SQLite connection.
    * **Deleted files (in `indexed_notes`, but no longer on disk):** Delete from `indexed_notes`, `graph_edges`, and `fts_blocks`.
    * **New or Modified files (`mtime_ns` differs or not in DB):**
        1. Open the `.vdp` file in read-only mode (`sqlite3.connect(f"file:{path}?mode=ro", uri=True)`).
        2. Read the single row from `note_meta`.
        3. If `note_meta.content_hash` differs from the cached `content_hash`, read `SELECT block_id, content FROM blocks` (never querying `assets`) and update `indexed_notes`, `graph_edges`, and `fts_blocks` in `index_cache.db`.
        4. Close the `.vdp` connection immediately.





### Workflow B: Opening a Note in the Editor

1. User clicks a note in the sidebar (`note_id` -> resolved via `indexed_notes.file_path`).
2. Python opens a connection to the `.vdp` file, runs `SELECT * FROM note_meta` and `SELECT * FROM blocks ORDER BY sort_order ASC`, and closes the connection (or holds it for the active session).
3. Return the JSON payload of metadata + blocks to SvelteKit.
4. When SvelteKit renders an image block containing an `asset_id`, it requests `get_asset(note_id, asset_id)`, which runs `SELECT mime_type, data FROM assets WHERE asset_id = ?` and returns the raw bytes.

### Workflow C: Saving / Patching a Note (Standard Edit or Class Notes Agent)

1. Open the target `.vdp` file and start a transaction (`with conn:`).
2. Apply the operation(s):
    * `APPEND_BLOCK` / `UPDATE_BLOCK`: `INSERT` or `UPDATE` the specific row in `blocks`.
    * `INSERT_MEDIA`: `INSERT` binary data into `assets`, `INSERT` raw input into `raw_messages`, `INSERT` structured block into `blocks`, and link them in `block_sources`.


3. Update `updated_at`, recompute `content_hash` (e.g., SHA-256 of concatenated `(block_id, updated_at)` pairs), and update `note_meta`.
4. Commit and close the `.vdp` connection.
5. Synchronously update that single note's row, edges, and `fts_blocks` entries inside `index_cache.db`.

---

## 8. Reference Python Implementation (`vdp_store.py`)

Below is the minimal, zero-dependency Python reference implementation for creating, reading, and writing `.vdp` files:

```python
import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

VDP_APP_ID = 0x53555348  # "SUSH"
VDP_SCHEMA_VERSION = 1

VDP_DDL = """
PRAGMA application_id = 1398100808; -- 0x53555348 ("SUSH")
PRAGMA user_version = 1;
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = TRUNCATE;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS note_meta (
    singleton       INTEGER PRIMARY KEY CHECK (singleton = 1) DEFAULT 1,
    note_id         TEXT NOT NULL,
    title           TEXT NOT NULL DEFAULT 'Untitled',
    created_at      INTEGER NOT NULL,
    updated_at      INTEGER NOT NULL,
    content_hash    TEXT NOT NULL,
    tags_json       TEXT NOT NULL DEFAULT '[]',
    links_json      TEXT NOT NULL DEFAULT '[]',
    properties_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS blocks (
    block_id        TEXT PRIMARY KEY,
    parent_block_id TEXT,
    type            TEXT NOT NULL,
    content         TEXT NOT NULL DEFAULT '',
    props_json      TEXT NOT NULL DEFAULT '{}',
    comments_json   TEXT NOT NULL DEFAULT '[]',
    sort_order      REAL NOT NULL,
    created_at      INTEGER NOT NULL,
    updated_at      INTEGER NOT NULL,
    FOREIGN KEY (parent_block_id) REFERENCES blocks(block_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_blocks_sort ON blocks(sort_order);

CREATE TABLE IF NOT EXISTS assets (
    asset_id        TEXT PRIMARY KEY,
    filename        TEXT NOT NULL,
    mime_type       TEXT NOT NULL,
    size_bytes      INTEGER NOT NULL,
    sha256          TEXT NOT NULL,
    data            BLOB NOT NULL,
    created_at      INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_assets_sha256 ON assets(sha256);

CREATE TABLE IF NOT EXISTS raw_messages (
    message_id      TEXT PRIMARY KEY,
    role            TEXT NOT NULL DEFAULT 'user',
    text_content    TEXT NOT NULL DEFAULT '',
    asset_id        TEXT,
    status          TEXT NOT NULL DEFAULT 'processed',
    created_at      INTEGER NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS block_sources (
    block_id        TEXT NOT NULL,
    message_id      TEXT NOT NULL,
    PRIMARY KEY (block_id, message_id),
    FOREIGN KEY (block_id) REFERENCES blocks(block_id) ON DELETE CASCADE,
    FOREIGN KEY (message_id) REFERENCES raw_messages(message_id) ON DELETE CASCADE
);
"""


def _now_ms() -> int:
    return int(time.time() * 1000)


def connect_vdp(vdp_path: Path, read_only: bool = False) -> sqlite3.Connection:
    """Opens a standard connection to a .vdp file with row dictionary support."""
    if read_only:
        uri = f"file:{vdp_path.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    else:
        conn = sqlite3.connect(str(vdp_path))
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = TRUNCATE;")
        conn.execute("PRAGMA synchronous = NORMAL;")
    conn.row_factory = sqlite3.Row
    return conn


def create_vdp_note(vdp_path: Path, title: str = "Untitled") -> str:
    """Creates a brand-new .vdp note file on disk and returns its note_id."""
    vdp_path.parent.mkdir(parents=True, exist_ok=True)
    note_id = str(uuid.uuid4())
    now = _now_ms()
    initial_hash = hashlib.sha256(f"{note_id}:{title}:{now}".encode()).hexdigest()

    conn = connect_vdp(vdp_path, read_only=False)
    try:
        with conn:
            conn.executescript(VDP_DDL)
            conn.execute(
                """
                INSERT INTO note_meta (singleton, note_id, title, created_at, updated_at, content_hash)
                VALUES (1, ?, ?, ?, ?, ?)
                """,
                (note_id, title, now, now, initial_hash),
            )
    finally:
        conn.close()

    return note_id


def read_vdp_note(vdp_path: Path) -> dict[str, Any]:
    """Reads metadata and all ordered blocks from a .vdp file (ignores heavy image blobs)."""
    conn = connect_vdp(vdp_path, read_only=True)
    try:
        meta_row = conn.execute("SELECT * FROM note_meta WHERE singleton = 1").fetchone()
        if not meta_row:
            raise ValueError(f"Invalid or uninitialized .vdp file: {vdp_path}")

        block_rows = conn.execute("SELECT * FROM blocks ORDER BY sort_order ASC").fetchall()

        return {
            "meta": {
                "note_id": meta_row["note_id"],
                "title": meta_row["title"],
                "created_at": meta_row["created_at"],
                "updated_at": meta_row["updated_at"],
                "content_hash": meta_row["content_hash"],
                "tags": json.loads(meta_row["tags_json"]),
                "links": json.loads(meta_row["links_json"]),
                "properties": json.loads(meta_row["properties_json"]),
            },
            "blocks": [
                {
                    "block_id": b["block_id"],
                    "parent_block_id": b["parent_block_id"],
                    "type": b["type"],
                    "content": b["content"],
                    "props": json.loads(b["props_json"]),
                    "comments": json.loads(b["comments_json"]),
                    "sort_order": b["sort_order"],
                    "created_at": b["created_at"],
                    "updated_at": b["updated_at"],
                }
                for b in block_rows
            ],
        }
    finally:
        conn.close()


def insert_vdp_asset(vdp_path: Path, filename: str, mime_type: str, raw_bytes: bytes) -> str:
    """Embeds a binary file (image/slide) inside the .vdp file, deduplicating by SHA-256."""
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    now = _now_ms()

    conn = connect_vdp(vdp_path, read_only=False)
    try:
        with conn:
            # Deduplicate if the exact same image is already inside this note
            existing = conn.execute(
                "SELECT asset_id FROM assets WHERE sha256 = ?", (sha256_hex,)
            ).fetchone()
            if existing:
                return existing["asset_id"]

            asset_id = f"ast_{uuid.uuid4().hex[:12]}"
            conn.execute(
                """
                INSERT INTO assets (asset_id, filename, mime_type, size_bytes, sha256, data, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (asset_id, filename, mime_type, len(raw_bytes), sha256_hex, raw_bytes, now),
            )
            return asset_id
    finally:
        conn.close()


def get_vdp_asset(vdp_path: Path, asset_id: str) -> tuple[str, bytes] | None:
    """Fetches a single binary asset's (mime_type, raw_bytes) on demand."""
    conn = connect_vdp(vdp_path, read_only=True)
    try:
        row = conn.execute(
            "SELECT mime_type, data FROM assets WHERE asset_id = ?", (asset_id,)
        ).fetchone()
        if not row:
            return None
        return row["mime_type"], bytes(row["data"])
    finally:
        conn.close()

```
