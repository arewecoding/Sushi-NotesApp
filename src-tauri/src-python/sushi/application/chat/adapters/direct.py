"""Direct grounded answer generation with one provider call."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Sequence

from openai import AsyncOpenAI

from sushi.application.chat.contracts import ChatTurn, GeneratedAnswer, RetrievedContext
from sushi.application.chat.errors import GenerationFailed, KnowledgeUnavailable


DEFAULT_SYSTEM_INSTRUCTION = (
    "You answer questions only from the provided note evidence. "
    "Cite supporting evidence using the numbered references like [1] and [2]. "
    "If the evidence is incomplete, say what is missing instead of guessing."
)


class DirectAnswerGeneratorAdapter:
    """Send one bounded grounded prompt to the configured model."""

    def __init__(
        self,
        *,
        client: Any,
        model: str,
        base_url: str | None = None,
        system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION,
        history_chars: int = 4_000,
    ) -> None:
        self._client = client
        self._model = model
        self._base_url = base_url
        self._system_instruction = system_instruction
        self._history_chars = history_chars

    @classmethod
    def from_config_dir(
        cls,
        config_dir: str | Path,
        *,
        history_chars: int = 4_000,
        system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION,
    ) -> "DirectAnswerGeneratorAdapter":
        config = _load_provider_config(Path(config_dir))
        api_key = config["api_key"]
        if not api_key:
            raise KnowledgeUnavailable()

        return cls(
            client=AsyncOpenAI(
                api_key=api_key,
                base_url=config["base_url"],
            ),
            model=config["model"],
            base_url=config["base_url"],
            system_instruction=system_instruction,
            history_chars=history_chars,
        )

    async def generate(
        self,
        *,
        query: str,
        context: RetrievedContext,
        history: Sequence[ChatTurn],
    ) -> GeneratedAnswer:
        prompt = self._render_prompt(query=query, context=context, history=history)
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": self._system_instruction},
                    {"role": "user", "content": prompt},
                ],
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            raise GenerationFailed() from exc

        answer = self._extract_text(response)
        if not answer:
            raise GenerationFailed()

        usage = getattr(response, "usage", None)
        return GeneratedAnswer(
            text=answer,
            model=getattr(response, "model", None) or self._model,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
        )

    def _render_prompt(
        self,
        *,
        query: str,
        context: RetrievedContext,
        history: Sequence[ChatTurn],
    ) -> str:
        parts = [
            "Use only the note evidence below when answering.",
            "If the evidence does not fully answer the question, say that directly.",
        ]
        history_text = self._render_history(history)
        if history_text:
            parts.append("Recent conversation:")
            parts.append(history_text)
        parts.append("Evidence:")
        parts.append(context.prompt_context)
        parts.append("Question:")
        parts.append(query)
        return "\n\n".join(parts)

    def _render_history(self, history: Sequence[ChatTurn]) -> str:
        if not history:
            return ""

        lines = [f"{turn.role.title()}: {turn.content.strip()}" for turn in history]
        return "\n".join(lines)[-self._history_chars :]

    @staticmethod
    def _extract_text(response: Any) -> str:
        choices = getattr(response, "choices", None) or ()
        if not choices:
            return ""
        message = getattr(choices[0], "message", None)
        content = getattr(message, "content", "")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            chunks: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                else:
                    text = getattr(item, "text", None)
                if text:
                    chunks.append(str(text))
            return "\n".join(chunks).strip()
        return str(content).strip()


def _load_provider_config(config_dir: Path) -> dict[str, str | None]:
    key_data = _read_json_object(config_dir / "google_api_key.json")
    rag_data = _read_json_object(config_dir / "rag_config.json")
    api_key = _non_empty_string(key_data.get("google_api_key")) or _non_empty_string(
        rag_data.get("google_api_key")
    )
    model = _non_empty_string(rag_data.get("llm_model")) or "gemini-2.5-flash"
    return {
        "api_key": api_key,
        "model": model,
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    }


def _read_json_object(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise KnowledgeUnavailable() from exc

    if not isinstance(payload, dict):
        raise KnowledgeUnavailable()
    return payload


def _non_empty_string(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None
