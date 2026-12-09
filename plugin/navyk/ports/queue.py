# SPDX-License-Identifier: MIT
"""Port: the queue of finished sessions waiting for review, and the list of reviewed ones."""

from typing import Any, Protocol

from navyk.core.models import QueueRow


class QueueStore(Protocol):
    def rows(self) -> list[QueueRow]: ...

    def save(self, rows: list[QueueRow]) -> None: ...

    def reviewed(self) -> list[dict[str, Any]]: ...

    def save_reviewed(self, rows: list[dict[str, Any]]) -> None: ...
