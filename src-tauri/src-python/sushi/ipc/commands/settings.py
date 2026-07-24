"""Settings IPC command handlers."""

from pytauri import AppHandle, Manager
from sushi.application.chat import KnowledgeRuntimeService
from sushi.vault_service import VaultService
from sushi.models import AppSettings, SaveSettingsRequest, SaveSettingsResponse
from sushi.logger import sys_log, LogSource, LogLevel
from sushi.ipc.registry import commands


@commands.command()
async def get_settings(app_handle: AppHandle) -> AppSettings:
    """Return current application settings."""
    import json

    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        knowledge_runtime: KnowledgeRuntimeService = Manager.state(
            app_handle, KnowledgeRuntimeService
        )

        # Read the vault path
        vault_path = str(vault_service.vault_path)

        # Read RAG config from the config dir
        config_dir = knowledge_runtime.config_dir
        config_path = config_dir / "rag_config.json"

        # Defaults
        embedding_model = "gemini-embedding-001"
        llm_model = "gemini-2.0-flash"
        google_api_key_raw = ""

        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config_data = json.load(f)
                embedding_model = config_data.get("embedding_model", embedding_model)
                llm_model = config_data.get("llm_model", llm_model)
                google_api_key_raw = config_data.get("google_api_key", "")
            except Exception:
                pass

        # Also check google_api_key.json
        if not google_api_key_raw:
            key_file = config_dir / "google_api_key.json"
            if key_file.exists():
                try:
                    with open(key_file, "r", encoding="utf-8") as f:
                        key_data = json.load(f)
                    google_api_key_raw = key_data.get("google_api_key", "")
                except Exception:
                    pass

        # Mask the API key
        api_key_set = bool(google_api_key_raw)
        if google_api_key_raw and len(google_api_key_raw) > 4:
            masked_key = "•" * (len(google_api_key_raw) - 4) + google_api_key_raw[-4:]
        elif google_api_key_raw:
            masked_key = "•" * len(google_api_key_raw)
        else:
            masked_key = ""

        # Get auto-save delay from active note default
        auto_save_delay = 2.5

        # Get RAG stats
        rag_status = knowledge_runtime.status()

        return AppSettings(
            vault_path=vault_path,
            google_api_key=masked_key,
            google_api_key_set=api_key_set,
            embedding_model=embedding_model,
            llm_model=llm_model,
            auto_save_delay=auto_save_delay,
            rag_enabled=rag_status.state in {"building", "ready"},
            faiss_vectors=rag_status.blocks_indexed,
            graph_nodes=0,
            graph_edges=0,
        )
    except Exception as e:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"get_settings failed: {e}")
        raise

@commands.command()
async def save_settings(
    body: SaveSettingsRequest, app_handle: AppHandle
) -> SaveSettingsResponse:
    """Save application settings to config files."""
    import json

    try:
        knowledge_runtime: KnowledgeRuntimeService = Manager.state(
            app_handle, KnowledgeRuntimeService
        )
        config_dir = knowledge_runtime.config_dir
        config_path = config_dir / "rag_config.json"
        key_file = config_dir / "google_api_key.json"

        restart_required = False
        changes_made = []

        # Load existing config
        config_data = {}
        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config_data = json.load(f)
            except Exception:
                pass

        # Save sushi_settings.json for vault path
        if body.vault_path is not None:
            settings_file = config_dir / "sushi_settings.json"
            settings_data = {}
            if settings_file.exists():
                try:
                    with open(settings_file, "r", encoding="utf-8") as f:
                        settings_data = json.load(f)
                except Exception:
                    pass
            settings_data["vault_path"] = body.vault_path

            config_dir.mkdir(parents=True, exist_ok=True)
            with open(settings_file, "w", encoding="utf-8") as f:
                json.dump(settings_data, f, indent=2)

            restart_required = True
            changes_made.append("vault path")

        # Update embedding model
        if body.embedding_model is not None:
            config_data["embedding_model"] = body.embedding_model
            restart_required = True
            changes_made.append("embedding model")

        # Update LLM model
        if body.llm_model is not None:
            config_data["llm_model"] = body.llm_model
            restart_required = True
            changes_made.append("LLM model")

        # Save rag_config.json
        if changes_made:
            config_dir.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config_data, f, indent=2)

        # Handle API key — save to google_api_key.json
        if body.google_api_key is not None:
            # Only save if it's not a masked value (contains • characters)
            if "•" not in body.google_api_key:
                config_dir.mkdir(parents=True, exist_ok=True)
                with open(key_file, "w", encoding="utf-8") as f:
                    json.dump({"google_api_key": body.google_api_key}, f, indent=2)
                restart_required = True
                changes_made.append("API key")

        msg = f"Updated: {', '.join(changes_made)}" if changes_made else "No changes"
        sys_log.log(LogSource.API, LogLevel.INFO, f"save_settings: {msg}")

        return SaveSettingsResponse(
            success=True,
            message=msg + (". Restart required." if restart_required else ""),
            restart_required=restart_required,
        )
    except Exception as e:
        sys_log.log(LogSource.API, LogLevel.ERROR, f"save_settings failed: {e}")
        return SaveSettingsResponse(
            success=False,
            message=str(e),
        restart_required=False,
        )
