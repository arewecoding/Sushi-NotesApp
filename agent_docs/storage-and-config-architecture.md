# Local Storage and Configuration Architecture Rules

Use this reference whenever writing or modifying code involving file paths, SQLite databases (`sushi.db`), configuration files (`config.json`), feature flags (`feature_flags.json`), media attachments, caches, or temporary files.

---

## 1. Never Write to the Application Installation Directory

- **Strict Rule:** Never read or write mutable user data, `config.json`, `feature_flags.json`, SQLite databases (`sushi.db`), or temporary files relative to the executable, source code directory, or Current Working Directory (`os.getcwd()` / `__file__`).
- **Why:** OS installation directories (like `C:\Program Files\Sushi`) are write-protected and get wiped during application updates.

---

## 2. Standardized Directory Resolution via `platformdirs`

Always use the Python `platformdirs` library (and `@tauri-apps/api/path` when accessed from the SvelteKit/PyTauri side) to resolve OS-native directories. Even though primary development is on Windows, `platformdirs` ensures cross-platform compatibility out of the box.

```python
from pathlib import Path
from platformdirs import user_config_dir, user_data_dir, user_cache_dir

APP_NAME = "Sushi"
APP_AUTHOR = "are.we"
```

Separate files into four distinct zones based on their lifecycle and portability:

### 1. Portable User Profile & Config (`user_config_dir(APP_NAME, APP_AUTHOR, roaming=True)`)

- **Windows Path:** `%APPDATA%\SushiApp\Sushi` (`C:\Users\<User>\AppData\Roaming\...`)
- **Contents:** `config.json`, `feature_flags.json`, UI preferences, keybindings, and portable user state.
- **Portability Goal:** Keep user-specific state clean and consolidated so a user can back up or copy-paste their data folder to a new machine and have it work immediately.

### 2. Persistent User Content / Vault (`user_data_dir` or User-Selected Vault Path)

- **Contents:** `sushi.db` (SQLite + FTS5 database) and the `media/` folder (uploaded images, slides, whiteboard captures).
- **Strict Relative Path Rule:** Inside `sushi.db` (such as in `raw_messages` or `blocks`), **NEVER** store absolute file paths (e.g., `C:\Users\Name\...`). Always store paths relative to the data root (e.g., `media/slide_01.png`) so the database remains 100% portable across different computers and OS usernames.
- **UX Requirement:** Provide an "Open Data Folder" action in the settings UI (using `os.startfile(path)` on Windows) so users can easily locate their hidden `AppData` folder for backups or manual config edits.

### 3. Heavy Local Cache (`user_cache_dir(APP_NAME, APP_AUTHOR)`)

- **Windows Path:** `%LOCALAPPDATA%\SushiApp\Sushi\Cache` (`C:\Users\<User>\AppData\Local\...`)
- **Contents:** Machine-specific or regenerable heavy data: downloaded local SLM weights, vector index caches, crash logs, and WebView2 rendering caches.
- **Rule:** The app must be able to function and rebuild anything in this folder if the user deletes it or migrates only their portable data folder to a new PC.

### 4. Temporary Scratchpad Data (`tempfile` module -> `%TEMP%`)

- **Windows Path:** `C:\Users\<User>\AppData\Local\Temp\...`
- **Contents:** Ephemeral files such as clipboard images awaiting OCR/LaTeX extraction in Class Notes Mode, audio chunks, or update installers.

---

## 3. Feature Flags & Config Pattern ("Defaults + Merge Override")

Never assume `feature_flags.json` or `config.json` already exists on disk, and never assume an existing file on disk contains all keys added in newer versions of the app.

- Always define a hardcoded `DEFAULT_FLAGS` / `DEFAULT_CONFIG` dictionary in Python.
- On startup, if the JSON file does not exist, create the parent directories (`mkdir(parents=True, exist_ok=True)`) and write the defaults to disk.
- If the file *does* exist, read it and merge the user's JSON values *over* the hardcoded defaults (`merged = {**DEFAULT_FLAGS, **user_flags}`). This guarantees new flags added in future updates automatically populate without breaking existing user configs.
- Wrap JSON parsing in a `try / except json.JSONDecodeError` block that safely falls back to `DEFAULT_FLAGS.copy()` (and logs a warning) in case the user manually edited the file and introduced a syntax error.

---

## 4. Temporary Data Lifecycle & Cleanup Rules

1. **Single-Operation Temp Files (Immediate Auto-Cleanup):**
   For one-off tasks (e.g., preprocessing an image before inserting into SQLite), always use Python's `tempfile.TemporaryDirectory(prefix="sushi_")` or `NamedTemporaryFile` inside a `with` context manager so the OS automatically wipes the files from `%TEMP%` the instant the block exits—even if an exception occurs.
2. **Session-Level Temp Files (Startup Sweep Pattern):**
   For temp files that must persist across multiple IPC calls during an active session (e.g., staging previews in the UI):
   - Store them inside a dedicated subfolder: `Path(tempfile.gettempdir()) / "Sushi_Session"`.
   - **Do not rely solely on exit hooks** (`atexit` or window close events) to clean up, as force-kills or crashes will bypass them and leave orphaned files behind.
   - **Mandatory Startup Sweep:** During the application boot sequence, wipe and recreate the `Sushi_Session` temp directory to guarantee clean disk usage on every launch.
