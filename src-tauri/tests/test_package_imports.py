"""Regression tests for an import-safe production package."""

from __future__ import annotations

import importlib
import sys
import unittest


class PackageImportTests(unittest.TestCase):
    def setUp(self) -> None:
        for module_name in (
            "pytauri",
            "sushi.bootstrap",
            "sushi",
        ):
            sys.modules.pop(module_name, None)

    def test_importing_sushi_does_not_load_tauri_or_bootstrap(self) -> None:
        package = importlib.import_module("sushi")

        self.assertEqual((), package.__all__)
        self.assertNotIn("sushi.bootstrap", sys.modules)
        self.assertNotIn("pytauri", sys.modules)

    def test_domain_contracts_can_be_imported_without_tauri(self) -> None:
        schemas = importlib.import_module(
            "sushi.domains.agents.system.agent.agent.common.schemas"
        )

        request = schemas.RunRequest(message="hello")
        self.assertEqual("hello", request.message)
        self.assertNotIn("sushi.bootstrap", sys.modules)
        self.assertNotIn("pytauri", sys.modules)

    def test_application_agent_contracts_can_be_imported_without_tauri(self) -> None:
        contracts = importlib.import_module("sushi.application.agents.contracts")

        request = contracts.AgentChatRequest(
            message="hello",
            session_id="session-1",
        )
        self.assertEqual("hello", request.message)
        self.assertNotIn("sushi.bootstrap", sys.modules)
        self.assertNotIn("pytauri", sys.modules)


if __name__ == "__main__":
    unittest.main()
