# Sushi Monorepo Architecture, Directory Structure & Component Documentation Rules

Use this reference when creating files, organizing directories, navigating or changing module boundaries, touching IPC contracts, or documenting how components connect.

---

## 1. Monorepo Directory Philosophy ("Screaming Architecture")

Sushi is a polyglot monorepo (`src/` SvelteKit, `src-tauri/src/` Rust shell, `src-tauri/src-python/sushi/` Python backend, `Canvas/canvas-engine/` Rust WASM). **The folder tree itself must tell the story of how the application works.** A developer or new agent browsing the directory tree—or jumping through imports—should immediately understand what a module does, which feature owns it, and how it connects to the rest of the app without getting lost.

### Core Directory Rules

1. **Vertical Domain Slicing Over Technical Bucket Sprawl:**
   - Organize code primarily by **feature / domain slice** (`notes`, `vault`, `editor`, `pdf`, `canvas`, `search`, `rag`, `chat`, `agents`, `settings`), not by giant flat technical buckets (`models/`, `views/`, `controllers/`, `helpers/`).
   - Everything needed to understand a domain slice (its UI components, local state/controllers, domain models, service logic, and migrations) should live inside that domain's directory.

2. **1:1 Cross-Layer Path Symmetry (Predictable Dependency Jumping):**
   When tracing a feature from the screen down to disk or WASM, directory and file names must mirror each other across layers:

   ```text
   [Svelte Feature UI]      src/lib/features/<domain>/...
          │
          ▼
   [Typed IPC Client]       src/lib/ipc/clients/<domain>.ts
          │
          ▼
   [Python IPC Command]     src-tauri/src-python/sushi/ipc/commands/<domain>.py
          │
          ▼
   [App Coordinator]        src-tauri/src-python/sushi/application/coordinators/<workflow>.py  (only if cross-domain)
          │
          ▼
   [Python Domain Slice]    src-tauri/src-python/sushi/domains/<domain>/
                            ├── service.py        # <Domain>Service
                            ├── models.py         # Domain entities & Pydantic schemas
                            ├── migrations.py     # Format migrations (if persisted)
                            └── ...
          │
          ▼
   [Infrastructure]         src-tauri/src-python/sushi/infrastructure/{filesystem,database,configuration,logging}/
          │
          ▼
   [Tests]                  src-tauri/tests/test_<domain>.py
   ```

3. **Strict Co-Location vs. `shared/` Promotion Rule:**
   - Keep helpers, types, sub-components, and stores **inside the feature/domain folder that uses them** by default.
   - Only move code into `src/lib/shared/` or `sushi/shared/` when it is used by **at least 2 independent domains** AND contains **zero domain-specific business logic**.

4. **No Mystery Meat or Catch-All Directories:**
   - **Never** create vague dumping-ground folders or files such as `misc/`, `helpers/`, `common/`, `utils2/`, `stuff/`, or `new/`.
   - Name every folder and file after the specific capability or concept it owns (e.g., `stroke_smoothing.py`, `coordinate_transform.ts`, `block_factory.py`).

5. **Shallow, Scannable Nesting Depth:**
   - Keep directory depth inside any package root (`src/lib/`, `sushi/`, `Canvas/canvas-engine/src/`) to **<= 3–4 levels**. If a path requires 6 levels of nested folders, flatten the hierarchy around clearer domain nouns.

6. **File-to-Primary-Export Mirroring:**
   - Every file name must match its primary exported symbol:
     - `VaultService` $\leftrightarrow$ `sushi/domains/vault/service.py` (or `vault_service.py`)
     - `CanvasBlock` $\leftrightarrow$ `CanvasBlock.svelte`
     - `blockPluginContract` $\leftrightarrow$ `blockPluginContract.ts`

---

## 2. Layered Dependency Rules

Dependencies flow **strictly downward**:

- **Frontend Routes (`src/routes/`)** stay thin and delegate immediately to `src/lib/app/` or `src/lib/features/`.
- **Feature Components (`src/lib/features/`)** never call raw Tauri `invoke` or `pyInvoke`; they call typed wrappers in `src/lib/ipc/clients/` or canvas adapters in `src/lib/canvas/`.
- **Python IPC Commands (`sushi/ipc/commands/`)** stay thin (`validate -> call service -> return ok/err envelope`).
- **Domain Modules (`sushi/domains/`)** never import from `sushi.ipc`, `sushi.application`, or sibling domains. Cross-domain workflows belong in `sushi/application/coordinators/`.
- **Infrastructure (`sushi/infrastructure/`)** never imports from `domains`, `application`, or `ipc`.
- **Rust Tauri Shell (`src-tauri/src/`)** owns process bootstrap, windowing, capabilities, and PyTauri embedding—never domain business logic.

---

## 3. Folder Restructuring & Refactor Protocol

Sushi's directory layout is actively evolving. Follow these rules when maintaining or restructuring folders:

1. **No Unsolicited Big-Bang Moves:** Do not reorganize unrelated folders during a feature or bugfix task. Keep new files aligned with the target structure above.
2. **Separate Moves from Behavior Changes:** When performing an approved folder restructuring, commit the file moves and import updates as a pure `refactor(SUSHI-###): ...` commit with **zero behavioral changes** before modifying logic.
3. **Preserve Compatibility Facades During Transitions:** Keep re-export shims in legacy paths (`src-tauri/src-python/sushi/*.py`) until repository-wide reference checks and tests confirm all callers have migrated.
4. **Verify Boundaries Automatically:** Always run after moving files or changing imports:
   ```powershell
   uv run --project src-tauri python ../scripts/check_architecture.py
   uv run --project src-tauri python -m unittest tests.test_architecture
   npm run check
   ```

---

## 4. General Component & System Documentation Standards

Code comments explain local mechanics; **general documentation (`documentation/` and `build_docs/permanent/architecture/`) explains the big picture** so no human or agent ever feels lost in the codebase.

### What Every Subsystem / Component Document Must Explain
Whenever documenting a major feature, domain service, engine module, or architectural slice in `documentation/`, structure it to answer three essential questions:

1. **What It Is (Role & Ownership):**
   - What user problem or system capability does this component own?
   - Which directory and files belong to it, and what is explicitly *out of scope* for it?
2. **How It Works Internally (Core Mechanism):**
   - Key data structures, state ownership (e.g., Svelte `$state` vs. Rust WASM engine state vs. SQLite), lifecycle, and invariants.
3. **How It Connects to the Rest of Sushi (Dependency & Data Flow Map):**
   - **Upstream Callers:** Which UI components, user actions, or IPC commands trigger it?
   - **Downstream Dependencies:** Which services, infrastructure adapters (`filesys.py`, `sushi.db`), or WASM modules does it call?
   - Include a concise ASCII or Mermaid flow diagram showing the end-to-end call path across layers.

### Documentation Sync Rule
- When a change adds a new domain/component, alters how two layers connect, or restructures folders, **update the corresponding guide in `documentation/` or architecture record in `build_docs/permanent/architecture/` in the same branch**. Stale architecture docs are treated as a bug.
