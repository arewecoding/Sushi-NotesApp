"""Static checks for frontend feature ownership and import boundaries."""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "src" / "lib"


class FrontendStructureTests(unittest.TestCase):
    def test_legacy_horizontal_directories_are_empty_or_absent(self) -> None:
        for name in ("client", "editor", "stores"):
            with self.subTest(name=name):
                directory = LIB / name
                files = list(directory.rglob("*")) if directory.exists() else []
                self.assertEqual([], [path for path in files if path.is_file()])

    def test_source_does_not_import_legacy_lib_paths(self) -> None:
        forbidden = (
            "$lib/client/",
            "$lib/components/",
            "$lib/editor/",
            "$lib/stores/",
        )
        violations: list[str] = []
        for pattern in ("*.ts", "*.svelte"):
            for path in (ROOT / "src").rglob(pattern):
                content = path.read_text(encoding="utf-8")
                for import_path in forbidden:
                    if import_path in content:
                        violations.append(
                            f"{path.relative_to(ROOT)} imports {import_path}"
                        )
        self.assertEqual([], violations)

    def test_feature_slices_and_ipc_boundary_exist(self) -> None:
        expected = (
            "canvas",
            "chat",
            "editor",
            "file-tree",
            "notes",
            "pdf",
            "search",
            "settings",
        )
        for feature in expected:
            with self.subTest(feature=feature):
                self.assertTrue((LIB / "features" / feature).is_dir())
        self.assertTrue((LIB / "ipc" / "clients" / "apiClient.ts").is_file())


if __name__ == "__main__":
    unittest.main()
