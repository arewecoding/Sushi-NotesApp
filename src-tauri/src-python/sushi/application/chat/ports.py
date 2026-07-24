"""Narrow dependencies required by the chat application use case."""

from __future__ import annotations

from typing import Protocol, Sequence

from sushi.application.chat.contracts import (
    ChatScope,
    ChatTurn,
    GeneratedAnswer,
    RetrievedContext,
)


class RetrieverPort(Protocol):
    async def retrieve(
        self,
        query: str,
        *,
        history: Sequence[ChatTurn],
        scope: ChatScope = "vault",
        note_id: str | None = None,
    ) -> RetrievedContext: ...


class AnswerGeneratorPort(Protocol):
    async def generate(
        self,
        *,
        query: str,
        context: RetrievedContext,
        history: Sequence[ChatTurn],
    ) -> GeneratedAnswer: ...


class ConversationStorePort(Protocol):
    async def load_recent(
        self,
        session_id: str,
        *,
        limit: int,
    ) -> tuple[ChatTurn, ...]: ...

    async def append_exchange(
        self,
        session_id: str,
        *,
        user_message: str,
        assistant_message: str,
        run_id: str,
    ) -> None: ...


class IdGeneratorPort(Protocol):
    def new_id(self, prefix: str) -> str: ...


class ClockPort(Protocol):
    def monotonic(self) -> float: ...
