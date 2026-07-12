"""Architecture smoke tests that require no third-party test runner."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CHECKER_PATH = ROOT / "scripts" / "check_architecture.py"
SPEC = importlib.util.spec_from_file_location("check_architecture", CHECKER_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load architecture checker: {CHECKER_PATH}")
CHECKER = importlib.util.module_from_spec(SPEC)
import sys
sys.modules[SPEC.name] = CHECKER
SPEC.loader.exec_module(CHECKER)

EXPECTED_COMMANDS = {
    "add_block",
    "close_pdf_cmd",
    "create_block_cmd",
    "create_canvas_file_cmd",
    "create_directory_cmd",
    "create_note",
    "create_note_in_dir",
    "delete_block",
    "delete_canvas_file_cmd",
    "delete_directory_cmd",
    "delete_note_cmd",
    "duplicate_note_cmd",
    "exit_app_cmd",
    "export_table_csv_cmd",
    "export_table_markdown_cmd",
    "frontend_log_cmd",
    "get_directory_contents",
    "get_feature_flags",
    "get_pdf_page_sizes_cmd",
    "get_resource_path_cmd",
    "get_settings",
    "get_sidebar",
    "load_canvas_block_cmd",
    "load_pdf_annotation_cmd",
    "log_error_cmd",
    "move_item_cmd",
    "move_note_cmd",
    "open_canvas_file_cmd",
    "open_note",
    "open_pdf_cmd",
    "parse_table_csv_cmd",
    "rag_build_index",
    "rag_query",
    "rag_status",
    "rename_canvas_file_cmd",
    "rename_directory_cmd",
    "rename_note_cmd",
    "render_pdf_page_cmd",
    "save_canvas_block_cmd",
    "save_canvas_file_cmd",
    "save_pdf_annotation_cmd",
    "save_settings",
    "search_deep",
    "search_fast",
    "update_block",
    "update_note_content",
}


class ArchitectureTests(unittest.TestCase):
    def test_python_dependency_direction(self) -> None:
        violations = CHECKER.check_python_boundaries()
        self.assertEqual([], [violation.render() for violation in violations])

    def test_ipc_commands_are_present_and_unique(self) -> None:
        names = CHECKER.registered_command_names()
        self.assertEqual(len(names), len(set(names)), "IPC command names must be unique")
        self.assertEqual(EXPECTED_COMMANDS, set(names), "IPC command surface changed")

    def test_compatibility_facade_registers_every_command_module(self) -> None:
        expected_modules = {
            "canvas",
            "diagnostics",
            "flags",
            "notes",
            "pdf",
            "rag",
            "search",
            "settings",
            "system",
            "tables",
            "vault",
        }
        self.assertEqual(expected_modules, CHECKER.facade_command_modules())

    def test_command_modules_import_structlog_when_configuring_logger(self) -> None:
        command_dir = (
            ROOT / "src-tauri" / "src-python" / "sushi" / "ipc" / "commands"
        )
        violations: list[str] = []
        for path in command_dir.glob("*.py"):
            content = path.read_text(encoding="utf-8")
            if "structlog.get_logger" in content and "import structlog" not in content:
                violations.append(path.name)
        self.assertEqual([], violations)

    def test_pdf_compatibility_modules_remain_available(self) -> None:
        package = ROOT / "src-tauri" / "src-python" / "sushi"
        service = (package / "pdf_service.py").read_text(encoding="utf-8")
        registry = (package / "pdf_registry.py").read_text(encoding="utf-8")
        self.assertIn("sushi.domains.pdf.service", service)
        self.assertIn("sushi.domains.pdf.registry", registry)

    def test_rag_compatibility_modules_remain_available(self) -> None:
        package = ROOT / "src-tauri" / "src-python" / "sushi"
        service = (package / "rag_service.py").read_text(encoding="utf-8")
        schema = (package / "rag" / "schema.py").read_text(encoding="utf-8")
        self.assertIn("sushi.domains.rag.service", service)
        self.assertIn("sushi.domains.rag.schema", schema)

    def test_agent_compatibility_modules_remain_available(self) -> None:
        package = ROOT / "src-tauri" / "src-python" / "sushi"
        service = (package / "agent_service.py").read_text(encoding="utf-8")
        system = (package / "agent_system" / "__init__.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("sushi.domains.agents.service", service)
        self.assertIn("sushi.domains.agents", system)

    def test_note_vault_compatibility_modules_remain_available(self) -> None:
        package = ROOT / "src-tauri" / "src-python" / "sushi"
        expected_targets = {
            "vault_service.py": "sushi.domains.vault.service",
            "cache_db.py": "sushi.domains.vault.index",
            "watcher.py": "sushi.domains.vault.watcher",
            "resource_manager.py": "sushi.domains.vault.resources",
            "filesys.py": "sushi.infrastructure.filesystem",
            "migrations.py": "sushi.domains.notes.migrations",
            "block_factory.py": "sushi.domains.notes.block_factory",
            "file_models.py": "sushi.domains.notes.models",
        }
        for filename, target in expected_targets.items():
            with self.subTest(filename=filename):
                content = (package / filename).read_text(encoding="utf-8")
                self.assertIn(target, content)


if __name__ == "__main__":
    unittest.main()
