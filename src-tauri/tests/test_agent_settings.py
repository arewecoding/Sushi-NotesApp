"""Behavioral tests for secure, shared agent configuration resolution."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SETTINGS_PATH = (
    ROOT
    / "src-tauri"
    / "src-python"
    / "sushi"
    / "domains"
    / "agents"
    / "system"
    / "agent"
    / "agent"
    / "settings.py"
)
SPEC = importlib.util.spec_from_file_location("sushi_agent_settings_test", SETTINGS_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load agent settings module: {SETTINGS_PATH}")
SETTINGS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SETTINGS
SPEC.loader.exec_module(SETTINGS)


AGENT_ENV = {
    key: value
    for key, value in os.environ.items()
    if not key.startswith("AGENT_SYSTEM_OPENAI__")
}


class AgentSettingsTests(unittest.TestCase):
    def test_source_code_does_not_supply_a_default_credential(self) -> None:
        with patch.dict(os.environ, AGENT_ENV, clear=True):
            settings = SETTINGS.Settings.from_config_dir(
                Path("missing-config"), env_file=None
            )

        self.assertIsNone(settings.openai.api_key)
        self.assertEqual(
            "agent_api_key_missing",
            settings.openai.missing_configuration_code(),
        )

    def test_key_file_and_rag_model_configure_the_agent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            (config_dir / "rag_config.json").write_text(
                json.dumps(
                    {
                        "google_api_key": "legacy-key",
                        "llm_model": "configured-model",
                    }
                ),
                encoding="utf-8",
            )
            (config_dir / "google_api_key.json").write_text(
                json.dumps({"google_api_key": "settings-ui-key"}),
                encoding="utf-8",
            )

            with patch.dict(os.environ, AGENT_ENV, clear=True):
                settings = SETTINGS.Settings.from_config_dir(
                    config_dir, env_file=None
                )

        self.assertEqual(
            "settings-ui-key", settings.openai.api_key.get_secret_value()
        )
        self.assertEqual("configured-model", settings.openai.model)

    def test_environment_overrides_local_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            (config_dir / "google_api_key.json").write_text(
                json.dumps({"google_api_key": "local-key"}),
                encoding="utf-8",
            )
            (config_dir / "rag_config.json").write_text(
                json.dumps({"llm_model": "local-model"}),
                encoding="utf-8",
            )
            environment = {
                **AGENT_ENV,
                "AGENT_SYSTEM_OPENAI__API_KEY": "environment-key",
                "AGENT_SYSTEM_OPENAI__MODEL": "environment-model",
            }

            with patch.dict(os.environ, environment, clear=True):
                settings = SETTINGS.Settings.from_config_dir(
                    config_dir, env_file=None
                )

        self.assertEqual(
            "environment-key", settings.openai.api_key.get_secret_value()
        )
        self.assertEqual("environment-model", settings.openai.model)
        self.assertIsNone(settings.openai.missing_configuration_code())

    def test_complete_environment_does_not_parse_unused_local_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            (config_dir / "google_api_key.json").write_text(
                "not-json", encoding="utf-8"
            )
            (config_dir / "rag_config.json").write_text(
                "not-json", encoding="utf-8"
            )
            environment = {
                **AGENT_ENV,
                "AGENT_SYSTEM_OPENAI__API_KEY": "environment-key",
                "AGENT_SYSTEM_OPENAI__MODEL": "environment-model",
            }

            with patch.dict(os.environ, environment, clear=True):
                settings = SETTINGS.Settings.from_config_dir(
                    config_dir, env_file=None
                )

        self.assertEqual("environment-model", settings.openai.model)

    def test_invalid_existing_config_is_reported_without_file_contents(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            (config_dir / "google_api_key.json").write_text(
                "not-json", encoding="utf-8"
            )

            with patch.dict(os.environ, AGENT_ENV, clear=True):
                with self.assertRaisesRegex(
                    SETTINGS.AgentConfigurationError,
                    r"Unable to read agent config google_api_key\.json",
                ):
                    SETTINGS.Settings.from_config_dir(config_dir, env_file=None)

    def test_production_python_contains_no_google_api_key_literals(self) -> None:
        production_root = ROOT / "src-tauri" / "src-python"
        key_pattern = re.compile(r"AIza[0-9A-Za-z_-]{20,}")
        violations: list[str] = []

        for path in production_root.rglob("*.py"):
            if key_pattern.search(path.read_text(encoding="utf-8")):
                violations.append(str(path.relative_to(ROOT)))

        self.assertEqual([], violations)


if __name__ == "__main__":
    unittest.main()
