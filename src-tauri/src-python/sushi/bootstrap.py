"""Sushi's PyTauri composition root and application lifecycle."""

# -- Structlog and flags must be configured before any other sushi imports --
from sushi.logging_config import configure_logging

configure_logging()

from sushi.flags import load_flags, write_default_flags  # noqa: E402

load_flags()
write_default_flags()

import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402

from anyio.from_thread import start_blocking_portal  # noqa: E402
from pytauri import AppHandle, Emitter, Manager, builder_factory, context_factory  # noqa: E402

from sushi.agent_service import AgentService  # noqa: E402
from sushi.application.chat.runtime_service import KnowledgeRuntimeService  # noqa: E402
from sushi.commands import commands  # noqa: E402
from sushi.domains.agents.system.agent.agent.settings import (  # noqa: E402
    AgentConfigurationError,
    Settings as AgentSettings,
)
from sushi.logger import LogLevel, LogSource, sys_log  # noqa: E402
from sushi.models import StartupProgressPayload  # noqa: E402
from sushi.pdf_service import PDFService  # noqa: E402
from sushi.rag_service import RAGService  # noqa: E402
from sushi.vault_service import VaultService  # noqa: E402


_CONFIG_DIR = Path(__file__).parent.parent.parent
_settings_file = _CONFIG_DIR / "sushi_settings.json"
_vault_path_str = ""

if _settings_file.exists():
    try:
        with open(_settings_file, "r", encoding="utf-8") as file:
            _settings = json.load(file)
            _vault_path_str = _settings.get("vault_path", "")
    except Exception:
        pass

if not _vault_path_str:
    _vault_path_str = os.environ.get(
        "SUSHI_VAULT_PATH",
        "C:/Users/ADMIN/Development/PyTauri/test project/test_1/sushi/sample_notes/",
    )

VAULT_PATH = Path(_vault_path_str)


def _emit_progress(app_handle: AppHandle, stage: str, message: str) -> None:
    """Emit a startup_progress event to the frontend loading screen."""
    done = stage == "ready"
    try:
        Emitter.emit(
            app_handle,
            "startup_progress",
            StartupProgressPayload(stage=stage, message=message, done=done),
        )
    except Exception as exc:
        sys_log.log(
            LogSource.SYSTEM,
            LogLevel.ERROR,
            f"Failed to emit startup_progress: {exc}",
        )


def setup(app_handle: AppHandle) -> None:
    """Initialize managed backend services before the app window opens."""
    _emit_progress(app_handle, "python_env", "Python environment ready")

    sys_log.log(
        LogSource.SYSTEM, LogLevel.INFO, f"Setting up VaultService at: {VAULT_PATH}"
    )
    if not VAULT_PATH.exists():
        try:
            VAULT_PATH.mkdir(parents=True, exist_ok=True)
            sys_log.log(
                LogSource.SYSTEM,
                LogLevel.INFO,
                f"Created vault directory: {VAULT_PATH}",
            )
        except Exception as exc:
            sys_log.log(
                LogSource.SYSTEM,
                LogLevel.ERROR,
                f"Failed to create vault: {exc}",
            )
            raise

    vault_service = VaultService(VAULT_PATH, app_handle)
    vault_service.start()
    Manager.manage(app_handle, vault_service)
    sys_log.log(
        LogSource.SYSTEM, LogLevel.INFO, "VaultService registered as managed state"
    )
    _emit_progress(app_handle, "vault_scan", "Vault index ready")

    sys_log.log(
        LogSource.SYSTEM,
        LogLevel.INFO,
        "Initializing KnowledgeRuntimeService...",
    )
    knowledge_runtime = KnowledgeRuntimeService(
        vault_path=VAULT_PATH,
        config_dir=_CONFIG_DIR,
    )
    knowledge_runtime.start()
    vault_service.add_note_event_listener(knowledge_runtime.handle_note_event)
    Manager.manage(app_handle, knowledge_runtime)
    sys_log.log(
        LogSource.SYSTEM,
        LogLevel.INFO,
        "KnowledgeRuntimeService registered as managed state",
    )
    _emit_progress(app_handle, "knowledge_reconcile", "Local search index ready")

    sys_log.log(LogSource.SYSTEM, LogLevel.INFO, "Initializing RAGService...")
    rag_service = RAGService(vault_path=VAULT_PATH, config_dir=_CONFIG_DIR)
    rag_service.start()
    Manager.manage(app_handle, rag_service)
    sys_log.log(
        LogSource.SYSTEM, LogLevel.INFO, "RAGService registered as managed state"
    )
    _emit_progress(app_handle, "rag_init", "Knowledge engine ready")

    rag_service.set_file_index(vault_service.db)
    sys_log.log(
        LogSource.SYSTEM, LogLevel.INFO, "RAGService: FileIndex wired for search"
    )
    _emit_progress(app_handle, "rag_wiring", "Legacy search pipeline wired")

    sys_log.log(LogSource.SYSTEM, LogLevel.INFO, "Initializing PDFService...")
    pdf_service = PDFService(
        vault_path=VAULT_PATH,
        resource_manager=vault_service.resource_manager,
    )
    Manager.manage(app_handle, pdf_service)
    sys_log.log(
        LogSource.SYSTEM, LogLevel.INFO, "PDFService registered as managed state"
    )

    sys_log.log(LogSource.SYSTEM, LogLevel.INFO, "Initializing AgentService...")
    try:
        agent_settings = AgentSettings.from_config_dir(_CONFIG_DIR)
    except AgentConfigurationError as exc:
        sys_log.log(LogSource.SYSTEM, LogLevel.WARNING, str(exc))
        agent_settings = AgentSettings()

    agent_service = AgentService(agent_settings)
    agent_service.start()
    Manager.manage(app_handle, agent_service)
    sys_log.log(
        LogSource.SYSTEM, LogLevel.INFO, "AgentService registered as managed state"
    )

    _emit_progress(app_handle, "ready", "Ready")
    sys_log.log(LogSource.SYSTEM, LogLevel.INFO, "Startup complete — emitted ready")


def main() -> int:
    """PyTauri application entry point."""
    with start_blocking_portal("asyncio") as portal:
        app = builder_factory().build(
            context=context_factory(),
            invoke_handler=commands.generate_handler(portal),
            setup=setup,
        )
        try:
            return app.run_return()
        finally:
            handle = getattr(app, "handle", app)
            if callable(handle):
                handle = handle()
            for service_type in (KnowledgeRuntimeService, RAGService, VaultService):
                try:
                    service = Manager.state(handle, service_type)
                except Exception:
                    continue
                stop = getattr(service, "stop", None)
                if callable(stop):
                    stop()
