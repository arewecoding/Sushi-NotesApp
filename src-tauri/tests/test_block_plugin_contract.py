"""Contract coverage for the grounded core Markdown block plugin."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from sushi.domains.notes.block_factory import TextBlock, UnifiedBlockFactory
from sushi.domains.notes.plugin_contract import (
    BlockPluginContractError,
    get_block_plugin,
    load_block_plugin_registry,
    parse_block_plugin_registry,
)


ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = (
    ROOT
    / "src-tauri"
    / "src-python"
    / "sushi"
    / "domains"
    / "notes"
    / "block-plugin-registry.json"
)


class BlockPluginRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    def test_packaged_registry_declares_grounded_markdown_contract(self) -> None:
        descriptors = load_block_plugin_registry()
        self.assertEqual(1, len(descriptors))
        markdown = get_block_plugin("core.markdown")
        self.assertEqual("text", markdown.block_type)
        self.assertEqual("1.0", markdown.version)
        self.assertEqual(
            {"render", "serialize", "deserialize", "version"},
            set(markdown.signatures),
        )
        self.assertEqual("available", markdown.full_page.status)
        self.assertEqual("RichTextBlock", markdown.full_page.adapter)
        self.assertEqual("planned", markdown.small_mode.status)
        self.assertIsNone(markdown.small_mode.adapter)

    def test_registry_rejects_missing_responsibility(self) -> None:
        payload = copy.deepcopy(self.payload)
        del payload["plugins"][0]["contract"]["serialize"]
        with self.assertRaisesRegex(BlockPluginContractError, "serialize"):
            parse_block_plugin_registry(payload)

    def test_registry_rejects_duplicate_plugin_ids_and_block_types(self) -> None:
        for field in ("pluginId", "blockType"):
            with self.subTest(field=field):
                payload = copy.deepcopy(self.payload)
                duplicate = copy.deepcopy(payload["plugins"][0])
                if field == "pluginId":
                    duplicate["blockType"] = "another-type"
                else:
                    duplicate["pluginId"] = "core.another"
                payload["plugins"].append(duplicate)
                with self.assertRaises(BlockPluginContractError):
                    parse_block_plugin_registry(payload)


class MarkdownBlockAdapterTests(unittest.TestCase):
    def test_create_is_complete_and_uses_registry_version(self) -> None:
        block = TextBlock.create("note-1", None, Path("."), content="# Sushi")
        self.assertTrue(block["block_id"])
        self.assertEqual("text", block["type"])
        self.assertEqual({"content": "# Sushi", "format": "markdown"}, block["data"])
        self.assertEqual(get_block_plugin("core.markdown").version, block["version"])
        self.assertEqual([], block["tags"])
        self.assertEqual([], block["backlinks"])

    def test_legacy_markdown_block_is_normalized_and_round_trips(self) -> None:
        legacy = {
            "block_id": "block-1",
            "type": "text",
            "data": {"content": "hello"},
            "version": "1",
        }
        normalized = UnifiedBlockFactory.deserialize_block(legacy)
        self.assertEqual("markdown", normalized["data"]["format"])
        self.assertEqual("1.0", normalized["version"])
        self.assertEqual([], normalized["tags"])
        self.assertEqual([], normalized["backlinks"])
        self.assertEqual(normalized, UnifiedBlockFactory.serialize_block(normalized))

    def test_invalid_markdown_payloads_are_rejected(self) -> None:
        valid = {
            "block_id": "block-1",
            "type": "text",
            "data": {"content": "hello", "format": "markdown"},
            "version": "1.0",
            "tags": [],
            "backlinks": [],
        }
        for mutation in (
            {"block_id": ""},
            {"version": "2.0"},
            {"data": {"content": 42, "format": "markdown"}},
            {"data": {"content": "hello", "format": "html"}},
            {"tags": None},
        ):
            with self.subTest(mutation=mutation):
                payload = {**valid, **mutation}
                with self.assertRaises(ValueError):
                    TextBlock.deserialize(payload)

    def test_unknown_block_types_remain_compatible_pass_through(self) -> None:
        block = {"block_id": "legacy-1", "type": "legacy", "data": {"opaque": True}}
        self.assertEqual(block, UnifiedBlockFactory.deserialize_block(block))
        self.assertEqual(block, UnifiedBlockFactory.serialize_block(block))


class FrontendMarkdownContractTests(unittest.TestCase):
    def test_frontend_adapter_consumes_canonical_registry(self) -> None:
        adapter = (
            ROOT / "src" / "lib" / "features" / "editor" / "core" / "blockPluginContract.ts"
        ).read_text(encoding="utf-8")
        self.assertIn("block-plugin-registry.json", adapter)
        self.assertIn('getBlockPlugin("core.markdown")', adapter)
        for responsibility in ("render", "serialize", "deserialize", "version"):
            self.assertIn(f'"{responsibility}"', adapter)

    def test_main_area_uses_contract_at_load_render_and_save_seams(self) -> None:
        main_area = (
            ROOT / "src" / "lib" / "app" / "components" / "layout" / "MainArea.svelte"
        ).read_text(encoding="utf-8")
        self.assertIn("deserializeBlockForEditing", main_area)
        self.assertIn("serializeBlockForPersistence", main_area)
        self.assertIn("isMarkdownBlock(block)", main_area)


if __name__ == "__main__":
    unittest.main()
