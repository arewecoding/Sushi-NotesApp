# Sushi Sandbox — Walkthrough

## What Was Built

A fully isolated, browser-debuggable development environment for the Sushi app. The frontend runs in Chrome/Edge (not Tauri's webview) and talks to the Python service layer over HTTP via FastAPI, giving you full DevTools access for debugging.

````carousel
![Note editing in the sandbox — full round-trip IPC over HTTP](C:\Users\ADMIN\.gemini\antigravity\brain\f18424cd-6b64-4137-8901-5fc7531ece22\sandbox_note_edit.png)
<!-- slide -->
![File tree with notes, PDFs, canvas files, and nested directories](C:\Users\ADMIN\.gemini\antigravity\brain\f18424cd-6b64-4137-8901-5fc7531ece22\sandbox_file_tree.png)
````

## Architecture

```mermaid
graph LR
    subgraph Browser ["Browser (localhost:5174)"]
        A["SvelteKit UI"]
        B["pyInvoke() shim"]
        C["WASM Canvas Engine"]
        A --> B
        A --> C
    end
    
    subgraph Python ["FastAPI (localhost:8765)"]
        D["HTTP Router"]
        E["VaultService"]
        F["PDFService"]
        G["KnowledgeRuntimeService"]
        D --> E
        D --> F
        D --> G
    end
    
    B -->|"fetch() POST"| D
    E -->|"read/write"| H["test-vault/"]
```

**Real app:** `pyInvoke()` → Tauri IPC → PyO3 → Python services
**Sandbox:** `pyInvoke()` → fetch shim → FastAPI → same Python services

---

## Files Created

### IPC Shim Layer (`sushi-sandbox/ipc-shim/`)

| File | Replaces | Key Exports |
|------|----------|-------------|
| [pytauri-shim.ts](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/ipc-shim/pytauri-shim.ts) | `tauri-plugin-pytauri-api` | `pyInvoke()` → `fetch()` |
| [tauri-event-shim.ts](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/ipc-shim/tauri-event-shim.ts) | `@tauri-apps/api/event` | `listen()`, `emit()` → no-ops |
| [tauri-window-shim.ts](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/ipc-shim/tauri-window-shim.ts) | `@tauri-apps/api/window` | `getCurrentWindow()` → mock |
| [tauri-core-shim.ts](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/ipc-shim/tauri-core-shim.ts) | `@tauri-apps/api/core` + `plugin-opener` | `invoke()`, `openUrl()`, `convertFileSrc()` |
| [tauri-dialog-shim.ts](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/ipc-shim/tauri-dialog-shim.ts) | `@tauri-apps/plugin-dialog` | `open()` → browser `prompt()` |

### Frontend Config (`sushi-sandbox/frontend/`)

| File | Purpose |
|------|---------|
| [vite.config.ts](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/frontend/vite.config.ts) | Aliases all Tauri imports to shims |
| [package.json](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/frontend/package.json) | Same deps minus Tauri packages |
| [svelte.config.js](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/frontend/svelte.config.js) | adapter-static, SPA fallback |

### Python API (`sushi-sandbox/python-api/`)

| File | Purpose |
|------|---------|
| [main.py](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/python-api/main.py) | FastAPI adapter — 30+ command routes |
| [pyproject.toml](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/python-api/pyproject.toml) | Same deps minus pytauri, plus FastAPI |
| [pytauri_stub/](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/python-api/pytauri_stub/__init__.py) | Satisfies `from pytauri import ...` |

### Scripts

| File | Purpose |
|------|---------|
| [start.ps1](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/start.ps1) | Boots both servers |
| [stop.ps1](file:///c:/Users/ADMIN/Development/PyTauri/test%20project/test_1/sushi-sandbox/stop.ps1) | Kills processes on ports 5174/8765 |

---

## How to Use

### Starting the Sandbox

**Option A: Manual (two terminals)**
```powershell
# Terminal 1: Python API
cd sushi-sandbox/python-api
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8765

# Terminal 2: Frontend  
cd sushi-sandbox/frontend
pnpm dev
```

**Option B: Automatic**
```powershell
cd sushi-sandbox
.\start.ps1
```

Then open **http://localhost:5174** in your browser.

### Stopping
```powershell
cd sushi-sandbox
.\stop.ps1
```

### After Adding Files to test-vault/

If you bulk-copy notes/PDFs into `test-vault/`, restart the Python API for a clean re-scan. The watcher handles individual file creates, but bulk copies can race.

---

## What Was Verified

| Test | Result |
|------|--------|
| Python API startup | ✅ Vault, PDF, and knowledge services initialize |
| Swagger docs at `/docs` | ✅ Full API documentation |
| `get_sidebar` returns notes | ✅ Empty list → populated list |
| Create note via UI | ✅ "Untitled Note" appears in sidebar |
| Open note in editor | ✅ Title + blocks render |
| Edit title → auto-save | ✅ "Hello Sandbox" saved to disk |
| File persisted to test-vault/ | ✅ `.jnote` file created |
| Bulk import (user's notes + PDFs) | ✅ All indexed after restart |
| Directory expansion in tree | ✅ Nested folders work (LAA/) |
| PDF files visible in tree | ✅ LADR CH1 shown |
| Canvas files visible | ✅ damnnnn shown |

---

## Known Limitations

| Feature | Status | Workaround |
|---------|--------|------------|
| Live Tauri events (tree-changed, note-deleted) | ❌ Stubbed | Manual page refresh (F5) |
| Native file dialogs | ❌ Stubbed | Browser `prompt()` for path input |
| `asset://` protocol for thumbnails | ✅ Shimmed | Routes through FastAPI `/resources/` |
| Stylus pressure input | ✅ Native | Works via PointerEvents API |
| Browser DevTools | ✅ Full | Console, Network, Performance, etc |

---

## Feature Transfer Protocol

Since sandbox uses **file copies** (not symlinks):

1. **Frontend changes:** Copy modified files from `sushi-sandbox/frontend/src/` back to `sushi/src/`
2. **Python service changes:** Copy from `sushi-sandbox/python-api/sushi/` back to `sushi/src-tauri/src-python/sushi/`
3. **New IPC commands:** Add `@commands.command()` wrappers in `commands.py`
4. **Verify:** Run `pnpm tauri dev` in the real app to smoke-test
