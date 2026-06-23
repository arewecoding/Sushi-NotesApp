import json
import uuid
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from pathlib import Path

from sushi.logger import sys_log, LogSource, LogLevel


# ==========================================
# Global Configuration
# ==========================================
CURRENT_BLOCK_VERSION = "1.0"
CURRENT_NOTE_VERSION = "1.0"
CURRENT_CANVAS_VERSION = "1.0"
CURRENT_BOOK_VERSION = "1.0"


def _generate_filename(title: str, file_id: str, extension: str) -> str:
    from sushi.filesys import slugify
    slug = slugify(title)
    short_id = file_id[:7]
    return f"{slug}-{short_id}.{extension}"


def _get_utc_now_str() -> str:
    # Use generic ISO 8601 or the strict Z format requested in the older schema
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# ==========================================
# 1. Note Schema Definitions
# ==========================================

@dataclass
class NoteBlock:
    block_id: str
    type: str
    data: Dict[str, Any]
    version: str = CURRENT_BLOCK_VERSION
    tags: List[str] = field(default_factory=list)
    backlinks: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "NoteBlock":
        return NoteBlock(
            block_id=data.get("block_id", str(uuid.uuid4())),
            type=data.get("type", "text"),
            data=data.get("data", {}),
            version=data.get("version", CURRENT_BLOCK_VERSION),
            tags=data.get("tags", []),
            backlinks=data.get("backlinks", []),
        )


@dataclass
class NoteMetadata:
    note_id: str
    title: str
    created_at: str
    last_modified: str
    version: str = CURRENT_NOTE_VERSION
    status: int = 0
    tags: List[str] = field(default_factory=list)
    last_known_path: Optional[str] = None

    def update_timestamp(self) -> None:
        self.last_modified = _get_utc_now_str()

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "NoteMetadata":
        default_time = _get_utc_now_str()
        return NoteMetadata(
            note_id=data.get("note_id", str(uuid.uuid4())),
            title=data.get("title", "Untitled Note"),
            created_at=data.get("created_at", default_time),
            last_modified=data.get("last_modified", default_time),
            version=data.get("version", CURRENT_NOTE_VERSION),
            status=data.get("status", 0),
            tags=data.get("tags", []),
            last_known_path=data.get("last_known_path", None),
        )


@dataclass
class NoteFile:
    """
    Wraps the raw JSON structure of a .jnote file.
    """
    metadata: NoteMetadata
    blocks: List[NoteBlock] = field(default_factory=list)
    custom_fields: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": self.metadata.to_dict(),
            "custom_fields": self.custom_fields,
            "blocks": [b.to_dict() for b in self.blocks],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], filepath: str = "Unknown") -> Optional["NoteFile"]:
        try:
            if "metadata" not in data:
                sys_log.log(LogSource.SYSTEM, LogLevel.ERROR, "Invalid NoteFile: Missing metadata", meta={"path": filepath})
                return None
            
            meta_obj = NoteMetadata.from_dict(data["metadata"])
            blocks_list = [NoteBlock.from_dict(b) for b in data.get("blocks", [])]

            return cls(
                metadata=meta_obj,
                blocks=blocks_list,
                custom_fields=data.get("custom_fields", {}),
            )
        except Exception as e:
            sys_log.log(LogSource.SYSTEM, LogLevel.ERROR, "Failed to parse NoteFile", meta={"error": str(e), "path": filepath})
            return None

    @classmethod
    def create(cls, title: str, vault_path: str) -> "NoteFile":
        """Generates a blank NoteFile and writes it to disk atomically."""
        from sushi.filesys import atomic_write
        now_str = _get_utc_now_str()
        new_id = str(uuid.uuid4())
        
        meta = NoteMetadata(
            note_id=new_id,
            title=title,
            created_at=now_str,
            last_modified=now_str,
            version=CURRENT_NOTE_VERSION,
            status=0,
            tags=[],
        )
        
        note = cls(metadata=meta)
        
        # Save to disk
        filename = _generate_filename(title, new_id, "jnote")
        file_path = Path(vault_path) / filename
        note.metadata.last_known_path = str(file_path.resolve())
        atomic_write(file_path, json.dumps(note.to_dict(), indent=2))
        sys_log.log(LogSource.SYSTEM, LogLevel.INFO, f"Created NoteFile on disk: {file_path}")
        
        return note


# ==========================================
# 2. Canvas Schema Definitions
# ==========================================

@dataclass
class CanvasFile:
    """
    Wraps the raw JSON structure of a .jcanvas file.
    """
    metadata: Dict[str, Any]
    background: Dict[str, Any]
    viewport: Dict[str, Any]
    strokes: List[Any] = field(default_factory=list)
    text_objects: List[Any] = field(default_factory=list)
    image_objects: List[Any] = field(default_factory=list)
    resources: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], filepath: str = "Unknown") -> Optional["CanvasFile"]:
        try:
            return cls(
                metadata=data.get("metadata", {}),
                background=data.get("background", {}),
                viewport=data.get("viewport", {}),
                strokes=data.get("strokes", []),
                text_objects=data.get("text_objects", []),
                image_objects=data.get("image_objects", []),
                resources=data.get("resources", {}),
            )
        except Exception as e:
            sys_log.log(LogSource.SYSTEM, LogLevel.ERROR, "Failed to parse CanvasFile", meta={"error": str(e), "path": filepath})
            return None

    @classmethod
    def create(cls, title: str, vault_path: str) -> "CanvasFile":
        """Generates a blank CanvasFile and writes it to disk atomically."""
        from sushi.filesys import atomic_write
        now_str = _get_utc_now_str()
        new_id = str(uuid.uuid4())
        
        metadata = {
            "file_id": new_id,
            "title": title,
            "created_at": now_str,
            "last_modified": now_str,
            "version": CURRENT_CANVAS_VERSION,
            "mode": "canvas"
        }
        
        background = {
            "type": "none",
            "color": "#d0d0d0",
            "spacing": 20,
            "tile_ref": None
        }
        
        viewport = {
            "offset_x": 0.0,
            "offset_y": 0.0,
            "scale": 1.0
        }
        
        canvas = cls(metadata=metadata, background=background, viewport=viewport)
        
        # Save to disk
        filename = _generate_filename(title, new_id, "jcanvas")
        file_path = Path(vault_path) / filename
        canvas.metadata["last_known_path"] = str(file_path.resolve())
        atomic_write(file_path, json.dumps(canvas.to_dict(), indent=2))
        sys_log.log(LogSource.SYSTEM, LogLevel.INFO, f"Created CanvasFile on disk: {file_path}")
        
        return canvas


# ==========================================
# 3. Book Schema Definitions
# ==========================================

@dataclass
class BookFile:
    """
    Wraps the raw JSON structure of a .jbook file.
    """
    metadata: Dict[str, Any]
    chapters: List[Any] = field(default_factory=list)
    custom_fields: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], filepath: str = "Unknown") -> Optional["BookFile"]:
        try:
            return cls(
                metadata=data.get("metadata", {}),
                chapters=data.get("chapters", []),
                custom_fields=data.get("custom_fields", {})
            )
        except Exception as e:
            sys_log.log(LogSource.SYSTEM, LogLevel.ERROR, "Failed to parse BookFile", meta={"error": str(e), "path": filepath})
            return None

    @classmethod
    def create(cls, title: str, vault_path: str) -> "BookFile":
        """Generates a blank BookFile and writes it to disk atomically."""
        from sushi.filesys import atomic_write
        now_str = _get_utc_now_str()
        new_id = str(uuid.uuid4())
        
        metadata = {
            "book_id": new_id,
            "title": title,
            "created_at": now_str,
            "last_modified": now_str,
            "version": CURRENT_BOOK_VERSION,
            "status": 0
        }
        
        book = cls(metadata=metadata)
        
        filename = _generate_filename(title, new_id, "jbook")
        file_path = Path(vault_path) / filename
        book.metadata["last_known_path"] = str(file_path.resolve())
        atomic_write(file_path, json.dumps(book.to_dict(), indent=2))
        sys_log.log(LogSource.SYSTEM, LogLevel.INFO, f"Created BookFile on disk: {file_path}")
        
        return book
