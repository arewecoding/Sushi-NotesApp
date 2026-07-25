"""Conversation-session helpers for the chat-first agent runtime."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from typing import Protocol

from sushi.application.agents.contracts import AgentChatTurn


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
