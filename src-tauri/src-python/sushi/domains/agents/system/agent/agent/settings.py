from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_GOOGLE_OPENAI_BASE_URL = (
    "https://generativelanguage.googleapis.com/v1beta/openai/"
)
DEFAULT_GOOGLE_MODEL = "gemini-2.5-flash"


class AgentConfigurationError(ValueError):
    """Raised when an existing agent configuration file is invalid."""


def _read_json_object(path: Path) -> dict[str, Any]:
    """Read an optional JSON object without ever logging secret values."""
    if not path.exists():
        return {}

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AgentConfigurationError(
            f"Unable to read agent config {path.name}"
        ) from exc

    if not isinstance(payload, dict):
        raise AgentConfigurationError(
            f"Agent config {path.name} must contain a JSON object"
        )
    return payload


def _non_empty_string(value: Any) -> str | None:
    """Return a stripped non-empty string or ``None``."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


class OpenAISettings(BaseSettings):
    """OpenAI API and Agents SDK configuration."""

    model_config = SettingsConfigDict(
        env_prefix="AGENT_SYSTEM_OPENAI__",
        env_file=".env",
        extra="ignore",
    )

    api_key: SecretStr | None = Field(
        default=None,
        description="Provider API key; never supplied by a source-code default",
    )
    base_url: str | None = Field(
        default=DEFAULT_GOOGLE_OPENAI_BASE_URL,
        description="Optional OpenAI-compatible provider base URL",
    )
    model: str = Field(
        default=DEFAULT_GOOGLE_MODEL,
        description="Default model to use",
    )
    orchestrator_model: str | None = Field(
        default=None,
        description="Optional override for the orchestrator",
    )
    max_turns: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Max tool turns before termination",
    )
    reasoning_effort: str | None = Field(
        default=None,
        description="Reasoning effort for capable models (low, medium, high)",
    )

    def configured_api_key(self) -> str | None:
        if self.api_key is None:
            return None
        value = self.api_key.get_secret_value().strip()
        return value or None

    def configured_model(self) -> str | None:
        value = self.model.strip() if isinstance(self.model, str) else ""
        return value or None

    def missing_configuration_code(self) -> str | None:
        if self.configured_api_key() is None:
            return "agent_api_key_missing"
        if self.configured_model() is None:
            return "agent_model_missing"
        return None


class OrchestratorSettings(BaseSettings):
    """Orchestrator-specific configuration."""

    model_config = SettingsConfigDict(
        env_prefix="AGENT_SYSTEM_ORCHESTRATOR__",
        env_file=".env",
        extra="ignore",
    )

    max_handoffs_per_request: int = Field(
        default=1,
        description="Max handoffs allowed per run",
    )
    max_tool_calls_per_request: int = Field(
        default=1,
        description="Max tool calls allowed per run",
    )


class Settings(BaseSettings):
    """Root configuration for the local agent system."""

    openai: OpenAISettings = Field(default_factory=OpenAISettings)
    orchestrator: OrchestratorSettings = Field(default_factory=OrchestratorSettings)

    @classmethod
    def from_config_dir(
        cls,
        config_dir: Path,
        *,
        env_file: str | Path | None = ".env",
    ) -> "Settings":
        """Resolve environment settings with the app's legacy config fallback.

        Precedence is environment/``.env``, ``google_api_key.json``, then the
        legacy credential in ``rag_config.json``. The separate key file wins
        over the legacy RAG field so a key saved from the Settings UI actually
        updates both RAG and chat after restart.
        """
        config_dir = Path(config_dir)
        openai = OpenAISettings(_env_file=env_file)
        updates: dict[str, Any] = {}
        api_key = None

        if openai.api_key is None:
            key_config = _read_json_object(config_dir / "google_api_key.json")
            api_key = _non_empty_string(key_config.get("google_api_key"))

        needs_rag_config = (
            openai.api_key is None and api_key is None
        ) or "model" not in openai.model_fields_set
        rag_config = (
            _read_json_object(config_dir / "rag_config.json")
            if needs_rag_config
            else {}
        )

        if openai.api_key is None:
            api_key = api_key or _non_empty_string(rag_config.get("google_api_key"))
            if api_key:
                updates["api_key"] = SecretStr(api_key)

        if "model" not in openai.model_fields_set:
            configured_model = _non_empty_string(rag_config.get("llm_model"))
            if configured_model is not None:
                updates["model"] = configured_model

        if updates:
            openai = openai.model_copy(update=updates)
        return cls(openai=openai)


def get_settings() -> Settings:
    """Return a new instance of the root settings."""
    return Settings()
