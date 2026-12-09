# SPDX-License-Identifier: MIT
"""Port: snapshots taken before a change, so it can be undone."""

from collections.abc import Sequence
from typing import Protocol


class SnapshotStore(Protocol):
    def create(self, label: str, root: str, rels: Sequence[str]) -> str:
        """Stores the given files or folders (relative to `root`) and returns the snapshot path."""
        ...

    def restore(self, snapshot: str, root: str) -> None:
        """Writes the snapshot back below `root`. Raises PortError."""
        ...

    def exists(self, snapshot: str) -> bool: ...

    def prune(self, keep: int) -> None:
        """Drops the oldest snapshots beyond `keep`. Never the ledger or the archive."""
        ...
