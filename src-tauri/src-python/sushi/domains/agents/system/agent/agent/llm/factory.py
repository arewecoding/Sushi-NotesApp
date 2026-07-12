from __future__ import annotations

from typing import Literal

from agents import (
    ModelSettings,
    RunConfig,
    set_default_openai_key,
)
from agents.model_settings import Reasoning
from agents.models.multi_provider import MultiProvider

from sushi.domains.agents.system.agent.agent.settings import Settings

LLMRole = Literal["orchestrator", "chat_title", "default"]


class LLMRuntimeFactory:
    """Build SDK model/provider objects from settings."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def is_configured(self) -> bool:
        """Return whether the selected provider has credentials configured."""
        return self._settings.openai.api_key is not None

    def configure_sdk_defaults(self) -> None:
        """Configure SDK global defaults needed by OpenAI-specific helpers."""
        if self._settings.openai.api_key is not None:
            set_default_openai_key(self._settings.openai.api_key.get_secret_value())

    def model_name(self, role: LLMRole) -> str:
        """Return the SDK model name for a harness role."""
        if role == "orchestrator" and self._settings.openai.orchestrator_model:
            return self._settings.openai.orchestrator_model
        return self._settings.openai.model

    def model_settings(self, role: LLMRole) -> ModelSettings:
        """Return SDK model settings."""
        kwargs: dict[str, object] = {}
        if self._settings.openai.reasoning_effort:
            kwargs["reasoning"] = Reasoning(effort=self._settings.openai.reasoning_effort)
        return ModelSettings(**kwargs)

    def model_provider(self) -> MultiProvider:
        """Return the SDK provider used to resolve model strings."""
        api_key = None
        if self._settings.openai.api_key is not None:
            api_key = self._settings.openai.api_key.get_secret_value()

        return MultiProvider(
            openai_api_key=api_key,
            openai_base_url=self._settings.openai.base_url,
        )

    def run_config(self, **kwargs: object) -> RunConfig:
        """Build a run config with the selected SDK model provider attached."""
        return RunConfig(model_provider=self.model_provider(), **kwargs)
