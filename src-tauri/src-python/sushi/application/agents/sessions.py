"""Conversation-session helpers for the chat-first agent runtime."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from collections import defaultdict, deque
from pathlib import Path
from typing import Protocol

from sushi.application.agents.contracts import AgentChatTurn

log = logging.getLogger(__name__)


class AgentConversationStore(Protocol):
    async def load_recent(
        self,
        session_id: str,
        *,
        limit: int,
    ) -> tuple[AgentChatTurn, ...]: ...

    async def append_exchange(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        run_id: str,
    ) -> None: ...


class InMemoryAgentConversationStore:
    """Process-local bounded conversation history, isolated by session ID."""

    def __init__(self, *, max_turns_per_session: int = 40) -> None:
        self._max_turns = max_turns_per_session
        self._sessions: dict[str, deque[AgentChatTurn]] = defaultdict(
            lambda: deque(maxlen=self._max_turns)
        )
        self._lock = asyncio.Lock()

    async def load_recent(
        self,
        session_id: str,
        *,
        limit: int,
    ) -> tuple[AgentChatTurn, ...]:
        async with self._lock:
            turns = tuple(self._sessions.get(session_id, ()))
        return turns[-limit:]

    async def append_exchange(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        run_id: str,
    ) -> None:
        del run_id  # Reserved for a future durable run/turn schema.
        async with self._lock:
            session = self._sessions[session_id]
            session.append(AgentChatTurn(role="user", content=user_message))
            session.append(AgentChatTurn(role="assistant", content=assistant_message))


class FileBackedAgentConversationStore:
    """Durable bounded conversation history, isolated by session ID."""

    def __init__(
        self,
        directory: Path,
        *,
        max_turns_per_session: int = 40,
    ) -> None:
        self._directory = Path(directory)
        self._max_turns = max_turns_per_session
        self._lock = asyncio.Lock()

    async def load_recent(
        self,
        session_id: str,
        *,
        limit: int,
    ) -> tuple[AgentChatTurn, ...]:
        async with self._lock:
            payload = self._read_payload(session_id)

        turns = tuple(
            AgentChatTurn(role=turn["role"], content=turn["content"])
            for turn in payload.get("turns", [])
            if _is_valid_turn(turn)
        )
        return turns[-limit:]

    async def append_exchange(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        run_id: str,
    ) -> None:
        async with self._lock:
            payload = self._read_payload(session_id)
            turns = [
                turn
                for turn in payload.get("turns", [])
                if _is_valid_turn(turn)
            ]
            turns.extend(
                [
                    {
                        "role": "user",
                        "content": user_message,
                        "run_id": run_id,
                    },
                    {
                        "role": "assistant",
                        "content": assistant_message,
                        "run_id": run_id,
                    },
                ]
            )
            payload = {
                "session_id": session_id,
                "turns": turns[-self._max_turns :],
            }
            self._write_payload(session_id, payload)

    def _session_path(self, session_id: str) -> Path:
        digest = hashlib.sha1(session_id.encode("utf-8")).hexdigest()
        return self._directory / f"{digest}.json"

    def _read_payload(self, session_id: str) -> dict[str, object]:
        path = self._session_path(session_id)
        if not path.exists():
            return {"session_id": session_id, "turns": []}

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            log.warning(
                "agent_conversation_store_read_failed session_id=%s path=%s",
                session_id,
                path,
            )
            return {"session_id": session_id, "turns": []}

        if not isinstance(payload, dict):
            return {"session_id": session_id, "turns": []}

        turns = payload.get("turns", [])
        if not isinstance(turns, list):
            turns = []

        return {"session_id": session_id, "turns": turns}

    def _write_payload(self, session_id: str, payload: dict[str, object]) -> None:
        path = self._session_path(session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )


def render_history(
    turns: tuple[AgentChatTurn, ...],
    *,
    max_chars: int = 4_000,
) -> str:
    """Render bounded prior conversation for a stateless model prompt."""
    if not turns:
        return ""

    lines = [f"{turn.role.title()}: {turn.content.strip()}" for turn in turns]
    return "\n".join(lines)[-max_chars:]


def _is_valid_turn(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    role = value.get("role")
    content = value.get("content")
    return role in {"user", "assistant"} and isinstance(content, str)
