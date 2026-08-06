"""
Sushi IPC Models
=================
All Pydantic models for PyTauri IPC communication.
Includes request/response DTOs and event payloads.
"""

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from typing import Dict, Any, Optional, List


# ==========================================
# Base Configuration
# ==========================================


class PyTauriModel(BaseModel):
    """Base model with automatic snake_case ↔ camelCase conversion."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        serialize_by_alias=True,
    )


# ==========================================
# Request Models (Frontend → Backend)
# ==========================================


class OpenNoteRequest(PyTauriModel):
    note_id: str


class ParseCSVPayload(PyTauriModel):
    csv_text: str
    delimiter: str


class ExportCSVPayload(PyTauriModel):
    columns: List[Dict[str, Any]]
    rows: List[Dict[str, Any]]
    delimiter: str


class ExportMarkdownPayload(PyTauriModel):
    columns: List[Dict[str, Any]]
    rows: List[Dict[str, Any]]


class CreateNoteRequest(PyTauriModel):
    title: str = "Untitled Note"


class UpdateNoteContentRequest(PyTauriModel):
    """Full note content update (title + blocks)."""

    note_id: str
    title: str
    blocks: List[Dict[str, Any]]


class GetDirectoryRequest(PyTauriModel):
    """Request directory contents. None/empty = vault root."""

    dir_path: Optional[str] = None


class CreateBlockRequest(PyTauriModel):
    note_id: str
    block_type: str
    content_data: Dict[str, Any]


class UpdateBlockRequest(PyTauriModel):
    note_id: str
    block_id: str
    new_data: Dict[str, Any]


class DeleteBlockRequest(PyTauriModel):
    note_id: str
    block_id: str


class VaultConfig(PyTauriModel):
    path: str


class CreateNoteInDirRequest(PyTauriModel):
    """Create a note in a specific directory."""

    title: str = "Untitled Note"
    dir_path: str


class DeleteNoteRequest(PyTauriModel):
    note_id: str


class DeleteDirectoryRequest(PyTauriModel):
    dir_path: str


class MoveItemRequest(PyTauriModel):
    """Move a file or directory to a destination directory."""

    source_path: str
    dest_dir: str


class DuplicateNoteRequest(PyTauriModel):
    note_id: str


class MoveNoteRequest(PyTauriModel):
    """Move a note (by ID) to a destination directory."""

    note_id: str
    dest_dir: str


class CreateDirectoryRequest(PyTauriModel):
    parent_path: str
    dir_name: str


class RenameNoteRequest(PyTauriModel):
    """Rename a note by ID."""

    note_id: str
    new_title: str


class RenameDirectoryRequest(PyTauriModel):
    """Rename a directory."""

    dir_path: str
    new_name: str


class CreateCanvasFileRequest(PyTauriModel):
    title: str = "Untitled Canvas"
    directory: str


class OpenCanvasFileRequest(PyTauriModel):
    path: str


class SaveCanvasFileRequest(PyTauriModel):
    file_id: str
    path: str
    canvas_data: Dict[str, Any]


class DeleteCanvasFileRequest(PyTauriModel):
    file_id: str
    path: str


class RenameCanvasFileRequest(PyTauriModel):
    """Rename a canvas or book file (preserving original extension)."""

    file_id: str
    old_path: str
    new_name: str  # filename stem only — extension is preserved automatically


class GetResourcePathRequest(PyTauriModel):
    note_id: str
    filename: str
    block_id: Optional[str] = None
    block_data: Optional[Dict[str, Any]] = None


class SaveCanvasBlockRequest(PyTauriModel):
    """Save an embedded canvas block inside a note."""

    note_id: str
    block_id: str
    canvas_ref: str           # e.g. "abc123.jcanvas" — stored in .sushi-resources/
    canvas_data: Dict[str, Any]
    thumbnail_data_url: Optional[str] = None   # Optional: base64 PNG data URL from the frontend thumbnail


class LoadCanvasBlockRequest(PyTauriModel):
    """Load an embedded canvas block's stored data."""

    note_id: str
    canvas_ref: str           # e.g. "abc123.jcanvas"


# ==========================================
# Response Models (Backend → Frontend)
# ==========================================


class OperationResponse(PyTauriModel):
    success: bool
    message: str = ""
    data: Optional[Dict[str, Any]] = None


class NoteListItem(PyTauriModel):
    """Simplified note metadata for sidebar display."""

    note_id: str
    note_title: str


class NoteContent(PyTauriModel):
    """Full note content returned to frontend."""

    note_id: str
    title: str
    blocks: List[Dict[str, Any]]


class DirectoryItem(PyTauriModel):
    """A directory in the file tree."""

    dir_path: str
    dir_name: str


class CanvasFileItem(PyTauriModel):
    """A canvas file (.jcanvas or .jbook) in the file tree."""

    file_id: str
    title: str
    file_type: str  # 'jcanvas' or 'jbook'
    file_path: str  # Absolute path to file


class DirectoryContents(PyTauriModel):
    """Contents of a directory — subdirs, notes, and canvas files."""

    subdirs: List[DirectoryItem]
    notes: List[NoteListItem]
    canvas_files: List[CanvasFileItem] = []


# ==========================================
# Event Payloads (Backend → Frontend via Emitter)
# ==========================================


class TreeChangedPayload(PyTauriModel):
    """Payload for tree-changed event."""

    changed_path: str
    event_type: str  # 'created', 'deleted', 'moved'


class NoteContentChangedPayload(PyTauriModel):
    """Payload for note-content-changed event (external edits)."""

    note_id: str


class NoteDeletedPayload(PyTauriModel):
    """Payload for note-deleted event (external file deletion)."""

    note_id: str


class StartupProgressPayload(PyTauriModel):
    """Payload for startup_progress event (granular backend initialization progress)."""

    stage: str       # e.g. "vault_scan", "rag_init", "ready"
    message: str     # Human-readable status
    done: bool       # True only when stage == "ready"


# ==========================================
# RAG Request / Response Models
# ==========================================


class RagQueryRequest(PyTauriModel):
    """Ask grounded chat a question over the vault or a single note."""

    query: str
    session_id: str = "default_session"
    scope: str = "vault"
    note_id: Optional[str] = None
    correlation_id: Optional[str] = None


class RagCitation(PyTauriModel):
    index: int
    note_id: str
    block_id: str
    note_title: str
    excerpt: str
    relevance_score: float


class RagRetrievalStats(PyTauriModel):
    blocks_retrieved: int
    blocks_reranked: int
    blocks_in_context: int
    context_truncated: bool


class RagUsage(PyTauriModel):
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class RagError(PyTauriModel):
    code: str
    message: str
    retryable: bool


class RagQueryResponse(PyTauriModel):
    """Typed grounded-chat success/error result."""

    status: str  # 'ok' | 'error'
    run_id: str
    session_id: str
    correlation_id: str
    answer: Optional[str] = None
    grounded: Optional[bool] = None
    strategy: Optional[str] = None
    query_original: Optional[str] = None
    query_optimized: Optional[str] = None
    citations: List[RagCitation] = Field(default_factory=list)
    retrieval: Optional[RagRetrievalStats] = None
    model: Optional[str] = None
    usage: Optional[RagUsage] = None
    latency: Dict[str, float] = Field(default_factory=dict)
    error: Optional[RagError] = None


class RagBuildIndexRequest(PyTauriModel):
    """Trigger a full rebuild of the RAG index over the entire vault.

    No parameters — always rebuilds from the vault root configured at startup.
    """

    pass


class RagBuildIndexResponse(PyTauriModel):
    """Lexical index rebuild result."""

    status: str  # 'ok' | 'error'
    state: str  # 'not_built' | 'building' | 'ready' | 'failed'
    notes_indexed: int
    blocks_indexed: int
    failed_notes: int
    last_rebuilt_at: Optional[str] = None
    message: str = ""


class RagStatusResponse(PyTauriModel):
    """Lexical index status snapshot."""

    state: str  # 'not_built' | 'building' | 'ready' | 'failed'
    notes_indexed: int
    blocks_indexed: int
    failed_notes: int
    last_rebuilt_at: Optional[str] = None
    message: str


# ==========================================
# Agent Chat Request / Response Models
# ==========================================


class AgentChatRequestModel(PyTauriModel):
    """Ask the chat-first Sushi agent a question."""

    message: str
    session_id: str = "default_session"
    correlation_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentChatResponse(PyTauriModel):
    """Typed result for a chat-first agent turn."""

    status: str  # 'ok' | 'error'
    run_id: str
    session_id: str
    correlation_id: str
    assistant_name: str
    output_text: str
    summary: Optional[str] = None
    model: Optional[str] = None
    error_code: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentStreamEventPayload(PyTauriModel):
    """Streaming event payload emitted during an agent turn."""

    type: str  # 'started' | 'delta' | 'completed' | 'error'
    run_id: str
    session_id: str
    correlation_id: str
    assistant_name: str
    text_delta: str = ""
    output_text: str = ""
    model: Optional[str] = None
    error_code: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ==========================================
# Search Request / Response Models
# ==========================================


class SearchRequest(PyTauriModel):
    """Search query for Tier 1 (fast) or Tier 2 (deep)."""

    query: str
    limit: int = 10


class SearchResultItem(PyTauriModel):
    """A single search result — either a note or a block."""

    result_type: str  # "note" | "block"
    note_id: str
    note_title: str
    block_id: Optional[str] = None
    block_snippet: Optional[str] = None
    score: Optional[float] = None


class SearchResponse(PyTauriModel):
    """Search results returned to the frontend."""

    status: str = "ok"
    strategy: str = "fts5"
    message: str = ""
    results: List[SearchResultItem] = Field(default_factory=list)


# ==========================================
# Settings Request / Response Models
# ==========================================


class AppSettings(PyTauriModel):
    """Full application settings returned to the frontend."""

    vault_path: str
    google_api_key: str  # masked: "•••••key" or empty
    google_api_key_set: bool
    embedding_model: str
    llm_model: str
    auto_save_delay: float  # seconds
    rag_enabled: bool
    faiss_vectors: int
    graph_nodes: int
    graph_edges: int


class SaveSettingsRequest(PyTauriModel):
    """Settings update from the frontend."""

    vault_path: Optional[str] = None
    google_api_key: Optional[str] = None  # None = don't change
    embedding_model: Optional[str] = None
    llm_model: Optional[str] = None
    auto_save_delay: Optional[float] = None


class SaveSettingsResponse(PyTauriModel):
    """Result of saving settings."""

    success: bool
    message: str = ""
    restart_required: bool = False


# ==========================================
# Error Code Constants
# ==========================================

CANVAS_NOT_FOUND = "CANVAS_NOT_FOUND"
SAVE_FAILED = "SAVE_FAILED"
LOAD_FAILED = "LOAD_FAILED"
INVALID_PAYLOAD = "INVALID_PAYLOAD"
RESOURCE_MISSING = "RESOURCE_MISSING"
ENGINE_ERROR = "ENGINE_ERROR"
NOTE_NOT_FOUND = "NOTE_NOT_FOUND"
PDF_NOT_FOUND = "PDF_NOT_FOUND"
PDF_RENDER_FAILED = "PDF_RENDER_FAILED"
PDF_ANNOTATION_SAVE_FAILED = "PDF_ANNOTATION_SAVE_FAILED"


# ==========================================
# Standardized Response Envelopes
# ==========================================


class OkResponse(BaseModel):
    """Envelope for successful IPC responses."""

    status: str = "ok"
    data: Any = None


class ErrorResponse(BaseModel):
    """Envelope for failed IPC responses."""

    status: str = "error"
    code: str
    message: str
    detail: Optional[Any] = None


def ok(data: Any = None) -> dict:
    """Return a standardized success envelope dict."""
    return OkResponse(data=data).model_dump()


def err(code: str, message: str, detail: Any = None) -> dict:
    """Return a standardized error envelope dict."""
    return ErrorResponse(code=code, message=message, detail=detail).model_dump()


# ==========================================
# Client Error Logging Payload
# ==========================================


class LogErrorPayload(PyTauriModel):
    """Payload for errors reported by the frontend or WASM engine."""

    source: str        # "rust_wasm" | "svelte"
    message: str
    stack: Optional[str] = None
    timestamp: Optional[str] = None

class FrontendLogPayload(PyTauriModel):
    """Payload for frontend console logs piped to the backend."""
    level: str         # "log" | "warn" | "error" | "debug" | "info"
    message: str
    timestamp: float


# ==========================================
# PDF Request / Response Models
# ==========================================


class OpenPdfRequest(PyTauriModel):
    """Open a PDF file for annotation."""
    path: str


class RenderPdfPageRequest(PyTauriModel):
    """Render a specific page of an open PDF."""
    pdf_id: str
    page_num: int


class SavePdfAnnotationRequest(PyTauriModel):
    """Save annotation data for a specific PDF page."""
    pdf_id: str
    page_num: int
    annotation_data: str  # serialized canvas JSON


class LoadPdfAnnotationRequest(PyTauriModel):
    """Load annotation data for a specific PDF page."""
    pdf_id: str
    page_num: int


class ClosePdfRequest(PyTauriModel):
    """Close an open PDF and free resources."""
    pdf_id: str


class GetPageSizesRequest(PyTauriModel):
    """Get all page dimensions without rendering."""
    pdf_id: str
