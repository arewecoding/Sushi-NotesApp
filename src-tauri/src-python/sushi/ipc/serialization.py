"""Serialization helpers shared by IPC handlers."""

from typing import Any, Dict

def _snake_to_camel(snake_str: str) -> str:
    components = snake_str.split("_")
    return components[0] + "".join(x.title() for x in components[1:])

def _dict_to_camel(d: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively converts dict keys from snake_case to camelCase.
    Bypasses the 'data' key for Blocks to preserve verbatim schema."""
    result = {}
    for key, value in d.items():
        camel_key = _snake_to_camel(key)
        if key == "data" and isinstance(value, dict):
            # Preserve inner block data schemas verbatim
            result[camel_key] = value
        elif isinstance(value, dict):
            result[camel_key] = _dict_to_camel(value)
        elif isinstance(value, list):
            result[camel_key] = [
                _dict_to_camel(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            result[camel_key] = value
    return result
