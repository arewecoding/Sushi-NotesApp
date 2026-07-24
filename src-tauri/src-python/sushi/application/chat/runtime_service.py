"""Managed runtime for the local lexical knowledge/chat pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from sushi.application.chat.adapters.direct import DirectAnswerGeneratorAdapter
from sushi.application.chat.adapters.knowledge import FtsRetrieverAdapter
from sushi.application.chat.adapters.runtime import (
    InMemoryConversationStore,
    SystemClock,
    UuidIdGenerator,
)
from sushi.application.chat.errors import KnowledgeUnavailable
from sushi.application.chat.use_case import ChatUseCase
from sushi.domains.knowledge.index import KnowledgeIndex
from sushi.logger import LogLevel, LogSource, sys_log


KnowledgeEvent = Literal["created", "modified", "moved", "deleted", "rescan"]


class KnowledgeRuntimeService:
    """Own the lexical index and grounded chat use case for app runtime."""

    def __init__(
        self,
        *,
        vault_path: Path,
        config_dir: Path,
        database_path: Path | None = None,
    ) -> None:
        self._vault_path = vault_path.resolve()
        self._config_dir = config_dir.resolve()
        self.index = KnowledgeIndex(self._vault_path, database_path)
        self.retriever = FtsRetrieverAdapter(self.index)
        try:
            self.generator = DirectAnswerGeneratorAdapter.from_config_dir(
                self._config_dir
            )
        except KnowledgeUnavailable:
            self.generator = _UnavailableAnswerGenerator()
        self.conversations = InMemoryConversationStore()
        self.chat = ChatUseCase(
            retriever=self.retriever,
            generator=self.generator,
            conversations=self.conversations,
            ids=UuidIdGenerator(),
            clock=SystemClock(),
        )
        self._closed = False

    def start(self):
        """Reconcile the local lexical index against disk at startup."""
        stats = self.index.rebuild()
        sys_log.log(
            LogSource.SYSTEM,
            LogLevel.INFO,
            "Knowledge runtime reconciled local search index",
            meta={
                "notes_indexed": stats.notes_indexed,
                "blocks_indexed": stats.blocks_indexed,
                "notes_failed": stats.notes_failed,
            },
        )
        return stats

    def rebuild(self):
        return self.index.rebuild()

    def status(self):
        return self.index.status()

    @property
    def config_dir(self) -> Path:
        return self._config_dir

    def stop(self) -> None:
        if self._closed:
            return
        self.index.close()
        self._closed = True
        sys_log.log(
            LogSource.SYSTEM,
            LogLevel.INFO,
            "Knowledge runtime closed local search index",
        )

    def handle_note_event(self, path_str: str, event_type: KnowledgeEvent) -> None:
        """Synchronize the lexical index after note lifecycle events."""
        if self._closed:
            return
        if event_type == "rescan":
            self._safe_rebuild(reason="rescan", path_str=path_str)
            return

        path = Path(path_str)
        if event_type == "deleted":
            self.index.delete_path(path)
            return

        if path.suffix != ".jnote" or not path.exists():
            return

        try:
            self.index.upsert_note(path)
        except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError) as exc:
            sys_log.log(
                LogSource.SYSTEM,
                LogLevel.WARNING,
                f"Knowledge runtime skipped {event_type} sync for {path.name}: {exc}",
            )

    def _safe_rebuild(self, *, reason: str, path_str: str) -> None:
        try:
            stats = self.index.rebuild()
            sys_log.log(
                LogSource.SYSTEM,
                LogLevel.INFO,
                "Knowledge runtime completed rebuild",
                meta={
                    "reason": reason,
                    "path": path_str,
                    "notes_indexed": stats.notes_indexed,
                    "blocks_indexed": stats.blocks_indexed,
                    "notes_failed": stats.notes_failed,
                },
            )
        except Exception as exc:
            sys_log.log(
                LogSource.SYSTEM,
                LogLevel.ERROR,
                f"Knowledge runtime rebuild failed during {reason}: {exc}",
            )


class _UnavailableAnswerGenerator:
    async def generate(self, *, query, context, history):
        del query, context, history
        raise KnowledgeUnavailable()
