from typing import Any

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class OpenAISettings(BaseSettings):
    """OpenAI API and Agents SDK configuration."""

    model_config = SettingsConfigDict(env_prefix="AGENT_SYSTEM_OPENAI__", env_file=".env", extra="ignore")

    api_key: SecretStr | None = Field(default=SecretStr("AIzaSyA_N_nO6LrE4qMA860KkzcoZ4-lgY8AwSw"), description="OpenAI/Gemini API key")
    base_url: str | None = Field(default="https://generativelanguage.googleapis.com/v1beta/openai/", description="Optional custom base URL")
    model: str = Field(default="gemma-4-31b-it", description="Default model to use")
    orchestrator_model: str | None = Field(default=None, description="Optional override for the orchestrator")
    max_turns: int = Field(default=10, description="Max tool turns before termination")
    reasoning_effort: str | None = Field(default=None, description="Reasoning effort for capable models (low, medium, high)")


class OrchestratorSettings(BaseSettings):
    """Orchestrator-specific configuration."""

    model_config = SettingsConfigDict(env_prefix="AGENT_SYSTEM_ORCHESTRATOR__", env_file=".env", extra="ignore")

    max_handoffs_per_request: int = Field(default=1, description="Max handoffs allowed per run")
    max_tool_calls_per_request: int = Field(default=1, description="Max tool calls allowed per run")


class Settings(BaseSettings):
    """Root configuration for the local agent system."""

    openai: OpenAISettings = Field(default_factory=OpenAISettings)
    orchestrator: OrchestratorSettings = Field(default_factory=OrchestratorSettings)

def get_settings() -> Settings:
    """Return a new instance of the root settings."""
    return Settings()
