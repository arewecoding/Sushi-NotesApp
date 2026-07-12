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
The following diagram illustrates the connectivity across the entire backend, including the RAG sub-system and infrastructure utilities.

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
        RAGSvc["RAGService / RAGPipeline"]
    end

    subgraph RAG_Engine ["3. RAG Knowledge Engine"]
        Router["Router / Optimizer"]
        Search["Hybrid Search (FTS5 + Vector)"]
        Graph["Knowledge Graph (NetworkX)"]
        Indexer["Indexer / Daemon"]
        Embed["Embeddings (Gemini + FAISS)"]
        LLM["LLM Client / Context Assembler"]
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
    Cmds --> RAGSvc
    CmdS --> ResMngr

    %% Service Coordination
    VaultSvc --> ResMngr
    VaultSvc --> BlockFact
    VaultSvc --> CacheDB
    VaultSvc --> Filesys
    VaultSvc --> Models

    %% RAG Integration
    RAGSvc --> Indexer
    RAGSvc --> Router
    RAGSvc --> Search
    RAGSvc --> Graph
    RAGSvc --> LLM
    
    Indexer --> Embed
    Indexer --> Graph
    Search --> Embed
    Search --> CacheDB
    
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
- **`__init__.py`**: Configures global state (logging, flags) and initializes singleton services like `VaultService` and `RAGService`.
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

## 5. RAG Sub-system Deep-Dive

The RAG engine is a sophisticated, multi-stage knowledge retrieval pipeline that synthesizes answers from the vault using a combination of keyword search, vector similarity, and graph traversal.

### 5.1 GraphRAG Pipeline Flow
The following diagram traces the lifecycle of a query as it traverses the agentic RAG sub-system.

```mermaid
graph LR
    %% Workflow nodes
    UserQuery["User Query"]
    Router["Agentic Router / Query Optimizer"]
    Search["Hybrid Search (FTS5 + FAISS)"]
    Reranker["LLM-Judge Reranker"]
    
    subgraph Strategy_Branch ["Strategy Selection"]
        Direct["Direct Recall Path"]
        Traversal["Contextual A* Traversal"]
    end
    
    Assembler["Context Assembler"]
    LLM["Gemini Synthesis"]
    Answer["Final Answer"]

    %% Flow connections
    UserQuery --> Router
    Router -- "Optimized Query" --> Search
    Search -- "Top-K Candidates" --> Reranker
    Reranker -- "Reranked Results" --> Strategy_Branch
    
    Direct --> Assembler
    Traversal --> Assembler
    
    Assembler -- "Assembled Context" --> LLM
    LLM --> Answer

    %% Database interactions
    Search -.-> CacheDB[(SQLite Index)]
    Search -.-> VectorDB[(FAISS Store)]
    Traversal -.-> KnowledgeGraph((NetworkX Graph))
```

### 5.2 `rag/indexer.py` (Content Ingestion)
- **Purpose**: Syncs `.jnote` content into the RAG database.
- **Policy**:
    - **Debounced Updates**: Uses `IndexerDaemon` to buffer writes, preventing CPU spikes during rapid saves.
    - **Hashing**: Computes block-level hashes to avoid redundant embedding calls.
- **Key Methods**:
    - `incremental_update(path)`: Processes a single file modification.
    - `build_full_index(vault_dir)`: Parallelized vault-wide re-scan.

### 5.3 `rag/embeddings.py` (Vector Management)
- **Purpose**: Manages the FAISS index and interfaces with the Google Gemini Embedding API.
- **Logic: Tombstone Compaction**:
    - Since FAISS `IndexFlatL2` does not natively support deletions without full rebuilds, `EmbeddingManager` uses a **Tombstone Strategy**.
    - Deleted block IDs are tracked in SQLite. When the tombstone ratio exceeds 20%, a background compaction job runs to rebuild the FAISS index from the remaining "live" vectors.

### 5.4 `rag/graph.py` (The Knowledge Graph)
- **Purpose**: Constructs a directed graph of note relationships and provides A* traversal tools.
- **Algorithm: Semantic A* Traversal**:
    - Uses NetworkX for pathfinding.
    - **Heuristic $h(n)$**: $1 - \text{cosine\_similarity}(\text{node}, \text{query})$.
    - **Edge Weight $g(n)$**: Defined by relationship type (Explicit Link = 0.1, Semantic Similarity = 0.5).
- **Goal**: Find non-obvious clusters of information that direct search might miss.

### 5.5 `rag/search.py` (Hybrid Retrieval)
- **Mechanism: Reciprocal Rank Fusion (RRF)**:
    - Merges results from SQLite FTS5 (Keyword) and FAISS (Semantic).
    - **Formula**: $RRFscore(d) = \sum_{r \in R} \frac{1}{k + r(d)}$, where $k=60$.
    - This ensures that a document appearing at the top of *either* search method is prioritized.

### 5.6 `rag/router.py` (Agentic Routing)
- **Purpose**: Uses an LLM to decide if a query is "Direct" (factual) or "Contextual" (relational).
- **Optimization**: Rewrites the user query into an "Optimized Query" that is better suited for vector search (e.g., expanding acronyms).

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
