# SPDX-License-Identifier: MIT
"""Port: the logs folder. Every log goes through it, so no log can grow without bound."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LogUsage:
    bytes_used: int
    files: int
    budget: int


class LogStore(Protocol):
    def append(self, name: str, text: str) -> None:
        """Adds to a live log. The file rotates at the byte cap. Never raises."""
        ...

    def write(self, name: str, text: str) -> None:
        """Replaces a per-pass log with the text, cut to the capture limit with a visible marker."""
        ...

    def read(self, name: str) -> str:
        """The live log and its rotated files, oldest text first."""
        ...

    def prune(self) -> int:
        """Deletes logs beyond the age limit and the folder budget, oldest first."""
        ...

    def usage(self) -> LogUsage: ...
