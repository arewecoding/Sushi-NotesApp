"""Local runtime implementations for conversation, IDs, and time."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
import time
from uuid import uuid4

from sushi.application.chat.contracts import ChatTurn


class InMemoryConversationStore:
    """Process-local bounded chat history, isolated by session ID."""

    def __init__(self, *, max_turns_per_session: int = 40) -> None:
        self._max_turns = max_turns_per_session
        self._sessions: dict[str, deque[ChatTurn]] = defaultdict(
            lambda: deque(maxlen=self._max_turns)
        )
        self._lock = asyncio.Lock()

    async def load_recent(
        self,
        session_id: str,
        *,
        limit: int,
    ) -> tuple[ChatTurn, ...]:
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
        del run_id  # Reserved for the durable conversation schema.
        async with self._lock:
            session = self._sessions[session_id]
            session.append(ChatTurn(role="user", content=user_message))
            session.append(ChatTurn(role="assistant", content=assistant_message))


class UuidIdGenerator:
    def new_id(self, prefix: str) -> str:
        return f"{prefix}_{uuid4().hex}"


class SystemClock:
    def monotonic(self) -> float:
        return time.perf_counter()
