# SPDX-License-Identifier: MIT
"""Port: the append-only ledger of every decision."""

from typing import Any, Protocol

type Entry = dict[str, Any]


class Ledger(Protocol):
    def append(self, entry: Entry) -> int:
        """Adds an entry, gives it the next id and returns it. Raises PortError."""
        ...

    def next_id(self) -> int: ...

    def entries(self) -> list[Entry]: ...
