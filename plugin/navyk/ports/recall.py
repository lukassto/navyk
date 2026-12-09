# SPDX-License-Identifier: MIT
"""Port: the local index of past sessions. Raises PortError when the store cannot be used."""

from typing import Protocol

from navyk.core.recall import RecallDoc, RecallHit, RecallQuery, RecallStats, RecallWindow


class RecallIndex(Protocol):
    def add_session(self, doc: RecallDoc) -> None:
        """Stores a session, replacing an earlier version of the same session."""
        ...

    def search(self, query: RecallQuery) -> list[RecallHit]:
        """Best matches first, at most one per session, at most `query.limit`."""
        ...

    def window(self, session_id: str, first: int, last: int) -> RecallWindow | None:
        """Passages `first` to `last` (1-based, inclusive), or None for an unknown session."""
        ...

    def forget(self, project: str) -> int:
        """Deletes the sessions of a project, or everything for an empty name. Returns the count."""
        ...

    def stats(self) -> RecallStats: ...

    def indexed_ids(self) -> frozenset[str]:
        """Every session the index has seen, including those without searchable text."""
        ...
