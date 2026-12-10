"""Shared declarative block/plugin contract loading and validation.

The JSON registry is the metadata authority shared with the Svelte frontend.
Executable adapters remain language-local and join through stable plugin IDs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any, Mapping


REGISTRY_RESOURCE = "block-plugin-registry.json"
SUPPORTED_SCHEMA_VERSION = 1
REQUIRED_RESPONSIBILITIES = frozenset(
    {"render", "serialize", "deserialize", "version"}
)
RENDER_STATUSES = frozenset({"available", "planned", "unavailable"})


class BlockPluginContractError(ValueError):
    """Raised when the shared block/plugin registry is malformed."""


@dataclass(frozen=True)
class RendererCapability:
    status: str
    adapter: str | None


@dataclass(frozen=True)
class BlockPluginDescriptor:
    plugin_id: str
    block_type: str
    version: str
    required_data: Mapping[str, str]
    data_defaults: Mapping[str, Any]
    signatures: Mapping[str, str]
    full_page: RendererCapability
    small_mode: RendererCapability


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise BlockPluginContractError(f"{label} must be an object")
    return value


def _non_empty_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BlockPluginContractError(f"{label} must be a non-empty string")
    return value


def _renderer(value: Any, label: str) -> RendererCapability:
    raw = _mapping(value, label)
    status = _non_empty_string(raw.get("status"), f"{label}.status")
    if status not in RENDER_STATUSES:
        allowed = ", ".join(sorted(RENDER_STATUSES))
        raise BlockPluginContractError(
            f"{label}.status must be one of: {allowed}"
        )
    adapter = raw.get("adapter")
    if adapter is not None and not isinstance(adapter, str):
        raise BlockPluginContractError(f"{label}.adapter must be a string or null")
    if status == "available" and not adapter:
        raise BlockPluginContractError(
            f"{label}.adapter is required when status is available"
        )
    return RendererCapability(status=status, adapter=adapter)


def _descriptor(value: Any, index: int) -> BlockPluginDescriptor:
    raw = _mapping(value, f"plugins[{index}]")
    contract = _mapping(raw.get("contract"), f"plugins[{index}].contract")
    missing = REQUIRED_RESPONSIBILITIES.difference(contract)
    if missing:
        raise BlockPluginContractError(
            f"plugins[{index}].contract missing: {', '.join(sorted(missing))}"
        )

    signatures: dict[str, str] = {}
    for responsibility in REQUIRED_RESPONSIBILITIES:
        responsibility_data = _mapping(
            contract[responsibility],
            f"plugins[{index}].contract.{responsibility}",
        )
        signatures[responsibility] = _non_empty_string(
            responsibility_data.get("signature"),
            f"plugins[{index}].contract.{responsibility}.signature",
        )

    render = _mapping(contract["render"], f"plugins[{index}].contract.render")
    data_schema = _mapping(raw.get("dataSchema"), f"plugins[{index}].dataSchema")
    required_data = _mapping(
        data_schema.get("required"), f"plugins[{index}].dataSchema.required"
    )
    defaults = _mapping(
        data_schema.get("defaults"), f"plugins[{index}].dataSchema.defaults"
    )
    for field_name, field_type in required_data.items():
        _non_empty_string(field_name, f"plugins[{index}].dataSchema field")
        _non_empty_string(
            field_type, f"plugins[{index}].dataSchema.required.{field_name}"
        )
        if field_name not in defaults:
            raise BlockPluginContractError(
                f"plugins[{index}].dataSchema.defaults missing {field_name}"
            )

    return BlockPluginDescriptor(
        plugin_id=_non_empty_string(raw.get("pluginId"), f"plugins[{index}].pluginId"),
        block_type=_non_empty_string(raw.get("blockType"), f"plugins[{index}].blockType"),
        version=_non_empty_string(raw.get("version"), f"plugins[{index}].version"),
        required_data=dict(required_data),
        data_defaults=dict(defaults),
        signatures=signatures,
        full_page=_renderer(render.get("fullPage"), f"plugins[{index}].contract.render.fullPage"),
        small_mode=_renderer(render.get("smallMode"), f"plugins[{index}].contract.render.smallMode"),
    )


def parse_block_plugin_registry(payload: Any) -> tuple[BlockPluginDescriptor, ...]:
    """Validate registry data and return immutable descriptors."""

    raw = _mapping(payload, "registry")
    if raw.get("schemaVersion") != SUPPORTED_SCHEMA_VERSION:
        raise BlockPluginContractError(
            f"unsupported registry schemaVersion: {raw.get('schemaVersion')!r}"
        )
    plugins = raw.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        raise BlockPluginContractError("registry.plugins must be a non-empty array")

    descriptors = tuple(_descriptor(plugin, index) for index, plugin in enumerate(plugins))
    plugin_ids = [descriptor.plugin_id for descriptor in descriptors]
    block_types = [descriptor.block_type for descriptor in descriptors]
    if len(plugin_ids) != len(set(plugin_ids)):
        raise BlockPluginContractError("pluginId values must be unique")
    if len(block_types) != len(set(block_types)):
        raise BlockPluginContractError("blockType values must be unique")
    return descriptors


@lru_cache(maxsize=1)
def load_block_plugin_registry() -> tuple[BlockPluginDescriptor, ...]:
    registry_path = files("sushi.domains.notes").joinpath(REGISTRY_RESOURCE)
    return parse_block_plugin_registry(json.loads(registry_path.read_text(encoding="utf-8")))


def get_block_plugin(plugin_id: str) -> BlockPluginDescriptor:
    for descriptor in load_block_plugin_registry():
        if descriptor.plugin_id == plugin_id:
            return descriptor
    raise KeyError(f"unknown block plugin: {plugin_id}")


def get_block_plugin_by_type(block_type: str) -> BlockPluginDescriptor:
    for descriptor in load_block_plugin_registry():
        if descriptor.block_type == block_type:
            return descriptor
    raise KeyError(f"unregistered block type: {block_type}")
