# SPDX-License-Identifier: MIT
"""Fakes of the small ports: clock, environment, ledger, queue and snapshots."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from navyk.core.models import QueueRow
from navyk.ports.errors import PortError
from navyk.ports.ledger import Entry
from tests.fakes.fs import MemoryFileSystem

FAILED = "injected failure"


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, **delta: float) -> None:
        self.current += timedelta(**delta)


class FakeEnvironment:
    def __init__(self, variables: dict[str, str] | None = None) -> None:
        self.variables = variables or {}
        self.python = (3, 13)
        self.tokens = 0
        self.terminal = False

    def get(self, key: str) -> str | None:
        return self.variables.get(key) or None

    def all(self) -> dict[str, str]:
        return dict(self.variables)

    def home(self) -> str:
        return "/home/owner"

    def cwd(self) -> str:
        return "/work/project"

    def token_hex(self, nbytes: int) -> str:
        """Distinct and predictable: a counter, so tests need no randomness."""
        self.tokens += 1
        return f"{self.tokens:0{2 * nbytes}x}"

    def is_terminal(self) -> bool:
        return self.terminal

    def python_version(self) -> tuple[int, int]:
        return self.python


class MemoryLedger:
    def __init__(self) -> None:
        self.rows: list[Entry] = []
        self.fail = False

    def entries(self) -> list[Entry]:
        return list(self.rows)

    def next_id(self) -> int:
        return len(self.rows) + 1

    def append(self, entry: Entry) -> int:
        if self.fail:
            raise PortError(FAILED)
        self.rows.append({"id": self.next_id(), **entry})
        return len(self.rows)


class MemoryQueue:
    def __init__(self) -> None:
        self.queued: list[QueueRow] = []
        self.done: list[dict[str, Any]] = []

    def rows(self) -> list[QueueRow]:
        return list(self.queued)

    def save(self, rows: list[QueueRow]) -> None:
        self.queued = list(rows)

    def reviewed(self) -> list[dict[str, Any]]:
        return list(self.done)

    def save_reviewed(self, rows: list[dict[str, Any]]) -> None:
        self.done = list(rows)


class MemorySnapshots:
    """Captures the files below the given paths, and writes them back on restore."""

    def __init__(self, fs: MemoryFileSystem) -> None:
        self.fs = fs
        self.taken: dict[str, dict[str, str]] = {}
        self.fail = False

    def create(self, label: str, root: str, rels: Sequence[str]) -> str:
        if self.fail:
            raise PortError(FAILED)
        bases = [f"{root}/{rel}" for rel in rels]
        content = {
            name: text
            for base in bases
            for name, text in self.fs.files.items()
            if name == base or name.startswith(base + "/")
        }
        path = f"/snapshots/{label}.tar.gz"
        self.taken[path] = content
        return path

    def restore(self, snapshot: str, root: str) -> None:
        if snapshot not in self.taken or self.fail:
            raise PortError(snapshot)
        self.fs.files.update(self.taken[snapshot])

    def exists(self, snapshot: str) -> bool:
        return snapshot in self.taken

    def prune(self, keep: int) -> None:
        for path in list(self.taken)[: max(len(self.taken) - keep, 0)]:
            del self.taken[path]
