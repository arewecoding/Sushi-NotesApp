"""Offline regression tests for the pinned OpenAI Agents SDK integration."""

from __future__ import annotations

from importlib import metadata
import unittest

from agents.usage import Usage
from openai.types.completion_usage import PromptTokensDetails


VERIFIED_AGENTS_VERSION = "0.18.2"


class AgentSdkCompatibilityTests(unittest.TestCase):
    def test_verified_agents_sdk_is_installed(self) -> None:
        self.assertEqual(
            VERIFIED_AGENTS_VERSION,
            metadata.version("openai-agents"),
        )

    def test_chat_completion_usage_includes_cache_write_tokens(self) -> None:
        """Guard the Gemini/OpenAI usage conversion that crashed chat."""
        usage = Usage(
            input_tokens_details=PromptTokensDetails(cached_tokens=0),
        )

        self.assertEqual(0, usage.input_tokens_details.cached_tokens)
        self.assertEqual(0, usage.input_tokens_details.cache_write_tokens)


if __name__ == "__main__":
    unittest.main()
