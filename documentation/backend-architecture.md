# Sushi Backend Architecture

This document provides a comprehensive deep-dive into the Python backend of the Sushi application. It serves as the definitive reference for understanding the layered service architecture, data ownership models, and the lifecycle of core components.

## 1. Architectural Philosophy

Sushi follows a strict **Layered Dependency Model**. Data and control flow only in one direction: downward from the UI bridge into the service layer and finally to the filesystem/database.

### Structural Layers
1. **IPC Bridge (Tauri / pytauri)**: The entry point from the Svelte frontend.
2. **Commands Layer (`commands.py`)**: Thin handlers that validate IPC payloads and dispatch to services.
3. **Service Layer (`*_service.py`)**: The "Brain" of the application. Contains all business logic, coordination, and state management.
4. **Data & I/O Layer (`filesys.py`, `cache_db.py`, `file_models.py`)**: Final authorities on data serialization and storage.

### Core Principles
- **Thin Handlers**: Command handlers must contain zero business logic. They are purely for orchestration.
- **Service Isolation**: Each service owns exactly one domain (e.g., `VaultService` owns the note tree). Services do not call each other directly to prevent circular dependencies.
- **Atomicity**: All filesystem writes must be atomic.
- **Echo Suppression**: The backend must intelligently distinguish between its own writes and external changes detected by the filesystem watcher.

---

## 2. Dependency Flow & Interconnectivity

The Sushi backend is organized into four distinct logical layers. Dependencies flow strictly **downward**: Commands call Services, and Services call Infrastructure/Data layers.

### 2.1 Main System Architecture
The following diagram illustrates the connectivity across the entire backend, including the local knowledge runtime and infrastructure utilities.

```mermaid
graph TD
    %% Define Layers
    subgraph IPC_Entry ["1. IPC & Coordination"]
        Init["__init__.py / __main__.py"]
        Cmds["commands.py (Handlers)"]
        Models["models.py (Envelopes)"]
    end

    subgraph Service_BRAIN ["2. Domain Services (Brain)"]
        VaultSvc["VaultService"]
        ResMngr["ResourceManager"]
        BlockFact["UnifiedBlockFactory"]
        ChatRuntime["KnowledgeRuntimeService"]
    end

    subgraph Knowledge_Runtime ["3. Local Knowledge Runtime"]
        LexicalIndex["KnowledgeIndex (SQLite + FTS5)"]
        Retriever["FtsRetrieverAdapter"]
        Generator["DirectAnswerGeneratorAdapter"]
        ChatUseCase["ChatUseCase"]
    end

    subgraph Infrastructure ["4. Infrastructure & Data"]
        Watcher["VaultWatcher (watchdog)"]
        CacheDB["FileIndex (SQLite)"]
        Filesys["filesys.py (Atomic I/O)"]
        FileModels["file_models.py (Storage)"]
        Migrations["migrations.py (Safety)"]
        Logger["logger.py / structlog"]
        Flags["flags.py (Feature Gates)"]
    end

    %% Entry Flow
    Init --> Cmds
    Cmds --> VaultSvc
    Cmds --> ChatRuntime
    CmdS --> ResMngr

    %% Service Coordination
    VaultSvc --> ResMngr
    VaultSvc --> BlockFact
    VaultSvc --> CacheDB
    VaultSvc --> Filesys
    VaultSvc --> Models

    %% Grounded chat integration
    ChatRuntime --> LexicalIndex
    ChatRuntime --> Retriever
    ChatRuntime --> Generator
    ChatRuntime --> ChatUseCase
    Retriever --> LexicalIndex
    
    %% Infrastructure Feedback
    Watcher -- notifications --> VaultSvc
    Watcher -- updates --> CacheDB
    Filesys -- uses --> FileModels
    Filesys -- uses --> Migrations
    Service_BRAIN -- logs --> Logger
    Infrastructure -- logs --> Logger
```

---

## 3. Infrastructure Layer Deep-Dive

The Infrastructure Layer provides the foundational utilities for persistence, filesystem monitoring, and error handling. It is strictly forbidden from importing from the Service or Command layers.

### 3.1 `cache_db.py` (The Index Authority)
- **Purpose**: Manages the local SQLite database (`sushi_vault.db`) that caches the metadata of the entire vault.
- **Ownership Policy**: Owns the relational schema for notes, directories, and registered canvas files.
- **Key Classes**:
    - `FileIndex`: The primary interface for DB operations.
    - `NoteMetadata`, `DirectoryMetadata`, `CanvasFileMetadata`: Pydantic models for DB rows.
- **Core Methods**:
    - `get_file_tree()`: Recursively builds the directory structure for the UI.
    - `add_metadata(meta)`: Upserts note info.
    - `get_metadata_by_short_id(id)`: Resolves filename-based IDs to absolute paths.

### 3.2 `filesys.py` (Atomic I/O)
- **Purpose**: Centralizes all interactions with the OS filesystem to ensure atomicity and prevent data corruption.
- **Policy**:
    - **No Raw `open()`**: Services must use `load_jnote` or `save_jnote`.
    - **Atomic Writes**: Uses a hidden `.tmp` file swap to ensure that a power failure during a save does not result in a truncated `.jnote` file.
- **Key Functions**:
    - `save_jnote(path, note_obj)`: Serializes a Pydantic `Note` to JSON and performs an atomic write.
    - `load_jnote(path)`: Reads and deserializes a note, automatically applying `migrations.py`.
    - `generate_filename(title, uuid)`: Standardizes the "Title [id].jnote" naming convention.

### 3.3 `watcher.py` (Filesystem Orchestrator)
- **Purpose**: A multi-threaded `watchdog` observer that monitors the vault for external changes (Git, Explorer, etc.).
- **Ownership Policy**: Acts as the primary trigger for `CacheDB` updates and UI tree refreshes.
- **Identity Resolution**: 
    - Implements a sophisticated **Move/Copy detection** logic. 
    - If a file is renamed, it uses internal `note_id` metadata to determine if it should update the existing record or create a new "fork" (in the case of a Duplicate).
- **Core Class**:
    - `VaultWatcher`: Manages the lifecycle of the observer thread.
    - `VaultEventHandler`: Dispatches events (`on_created`, `on_deleted`, etc.) to the `VaultService` via callbacks.

### 3.4 `logging_config.py` & `logger.py` (Structured Observability)
- **Purpose**: Configures `structlog` and standard logging for synchronous, high-performance trace management.
- **Policy**:
    - **No Formatted Strings**: Logging must pass variables as keyword arguments to maintain machine-readability.
    - **Piped Tracer**: All Svelte logs are intercepted and interleaved with backend logs in `debug_trace.log`.
- **Key Component**:
    - `sys_log`: The unified global logging shim.

### 3.5 `migrations.py` (Format Stability)
- **Purpose**: A safety pipeline that transforms deprecated JSON schemas into modern versions during the load path.
- **Ownership Policy**: Owns the version-to-version logic for blocks, notes, and canvas formats.
- **Safety**: Always performs dry-run validations before committing to an overwrite.

### 3.6 `flags.py` (Runtime Feature Gates)
- **Purpose**: Loads persistence-based feature flags (`flags.json`) to control Phase-bounded feature visibility.
- **Mechanism**: Provides a global `flag("feature_name")` helper used by both Python and Svelte to gate experimental code.

### 3.7 `models.py` (Standard Envelopes)
- **Purpose**: Central location for Pydantic models that define the "Envelope" of communication.
- **Common Models**:
    - `ResponseEnvelope[T]`: The standard `ok / err` wrapper.
    - `VaultReadyPayload`: Handshake event for frontend initialization.

### 3.8 `file_models.py` (Storage Protocols)
- **Purpose**: Defines the authoritative Pydantic models for the persistent state.
- **Key Types**: `Note`, `NoteBlock`, `CanvasFile`.

### 3.9 `__init__.py` & `__main__.py` (Bootstrap)
- **`__init__.py`**: Configures global state (logging, flags) and initializes singleton services like `VaultService` and `KnowledgeRuntimeService`.
- **`__main__.py`**: Entry point for the executable; handles multiprocessing freeze support.

---

## 4. Service Layer Deep-Dive

### 4.1 `commands.py` (IPC Gateway)
- **Purpose**: Thin interface between Svelte and Python services.
- **Policy**: No business logic; strict Pydantic validation; error containment with standard envelopes.

### 4.2 `vault_service.py` (Vault Orchestrator)
- **Purpose**: Manages the note lifecycle, auto-save timers, and sidebar state.
- **Service Interfaces**:
    - `get_or_open_note(id)`: Thread-safe note retrieval.
    - `update_active_note_content(id, title, blocks)`: Marshaling raw UI data into `file_models`.
- **Policy**: Dominant authority over the note tree; implements TTL-based echo suppression.

### 4.3 `resource_manager.py` (Asset Authority)
- **Purpose**: Lazy provisioning and resolution of sidecar assets (`.jcanvas`, thumbnails).
- **Interface**:
    - `provision_canvas(block_id, note_dir)`: Generates background assets for canvas blocks.
    - `get_resource_url(block_id)`: Maps internal IDs to serveable local paths.

### 4.4 `block_factory.py` (Block Construction)
- **Purpose**: Central registry for block schemas.
- **Classes**:
    - `UnifiedBlockFactory`: The primary build-dispatcher. Inputs: `block_type`, `note_id`.
    - `TextBlock`, `CanvasBlock`, `CodeBlock`, etc.: Specialized builders.

---

## 5. Grounded Knowledge Runtime Deep-Dive

The grounded chat path uses a small local lexical runtime. Retrieval is fully
offline and deterministic. A single optional model call is used only after
bounded context has already been assembled from indexed note blocks.

### 5.1 Grounded chat flow
The following diagram traces the lifecycle of a query through the lexical
baseline.

```mermaid
graph LR
    %% Workflow nodes
    UserQuery["User Query"]
    Search["KnowledgeIndex search (FTS5)"]
    Scope["Vault / Current-note scope"]
    Assembler["Bounded context + citations"]
    LLM["Optional answer generation"]
    Answer["Final Answer"]

    %% Flow connections
    UserQuery --> Scope
    Scope --> Search
    Search -- "Ordered hits" --> Assembler
    Assembler -- "Assembled Context" --> LLM
    LLM --> Answer

    %% Database interactions
    Search -.-> CacheDB[(SQLite FTS5 Index)]
```

### 5.2 `domains/knowledge/index.py` (Content ingestion and retrieval)
- **Purpose**: Owns the lexical SQLite database, FTS5 schema, rebuild logic,
  incremental upserts, and deterministic retrieval.
- **Policy**:
    - Startup performs a full reconcile against the vault.
    - Create, save, move, and delete events update the index transactionally.
    - Retrieval supports both vault-wide and current-note scopes.
- **Key Methods**:
    - `rebuild()`: Replaces the indexed state from disk.
    - `upsert_note(path)`: Re-indexes exactly one note.
    - `search(query, limit, note_id)`: Returns ordered `KnowledgeHit` rows.

### 5.3 `application/chat/adapters/knowledge.py` (Context assembly)
- **Purpose**: Maps lexical hits into bounded grounded context for the chat use
  case.
- **Policy**:
    - Only cited blocks may appear in the prompt context.
    - Citations exclude filesystem paths.
    - Context truncation is explicit and testable.

### 5.4 `application/chat/adapters/direct.py` (Answer generation)
- **Purpose**: Performs the optional final model call after retrieval is done.
- **Policy**:
    - Retrieval never requires network access or an API key.
    - Provider failures become safe typed errors instead of fallback prose.

---

## 6. Core Service Deep-Dive

### 6.1 `VaultService` & `ActiveNote`
The `VaultService` coordinates memory-resident notes with the persistent file system.

- **`ActiveNote` Lifecycle**:
    - **Auto-Save**: A 2.5s debounced timer flushes Pydantic models to disk via `filesys.atomic_write`.
    - **Echo Suppression**: Prevents `VaultWatcher` from triggering a reload when the system saves its own file.
- **`ActiveFileTree`**: Reactive navigation state that updates in real-time as files move on disk.

### 6.2 `ResourceManager` (Asset Sidecars)
- **Storage**: Sidecar files are stored in `.sushi-resources/` relative to the `.jnote`.
- **Integrity**: Automatically recovers missing `.jcanvas` files and re-triggers thumbnail generation if corruption is detected.

### 6.3 `UnifiedBlockFactory` (Object Creation)
Standardized registry for all block types.
- **Input Syntax**: `build_block(type, note_id, **kwargs)`
- **Types**: `TextBlock`, `CanvasBlock`, `CodeBlock`, `TodoBlock`.
- **Policy**: Every block is assigned a immutable `uuid4` at birth.
- **Grounded Plugin Contract**: `core.markdown` is the first block whose
  render/serialize/deserialize/version metadata is owned by the shared
  `block-plugin-registry.json`. Python's `TextBlock` and the frontend Markdown
  adapter consume that same entry. Other block factories remain on their
  existing paths until the contract is generalized by later foundation work.
- **Compatibility**: Markdown keeps persisted type `text` and `.jnote` storage.
  Legacy missing defaults are normalized; unregistered block types pass through
  without being misclassified as Markdown.

---

## 7. Data Protocols & Persistence

### 7.1 Serialization Pipeline
- **Snake to Camel**: The IPC layer automatically converts Python `snake_case` to Svelte `camelCase` to maintain language idiomaticity.
- **Atomic Swap**: Files are written to `.tmp` first, then renamed to the target filename to ensure zero-byte writes never reach the vault.

### 7.2 File Formats
- **`.jnote`**: Primary note format (JSON).
- **`.jcanvas`**: Drawing state (Proprietary JSON for WASM engine).
- **`.sushi-resources/`**: Opaque sidecar folder.

---

## 8. Diagnostic Logging Pipeline

Sushi implements a **Unified Trace Access** system. 
- **Interleaving**: Frontend `console.log` is captured via IPC and merged into the backend `structlog` stream.
- **Persistence**: All logs are written to `debug_trace.log` at the project root for autonomous debugging.
