# SPDX-License-Identifier: MIT
"""The review queue and the reviewed list as JSON Lines files."""

from typing import Any

from navyk.adapters.jsonl import read_rows, write_rows
from navyk.core.models import QueueRow
from navyk.ports.filesystem import FileSystem


class JsonlQueue:
    def __init__(self, fs: FileSystem, queue_path: str, reviewed_path: str) -> None:
        self._fs = fs
        self._queue = queue_path
        self._reviewed = reviewed_path

    def rows(self) -> list[QueueRow]:
        parsed = (QueueRow.from_json(r) for r in read_rows(self._fs, self._queue))
        return [row for row in parsed if row is not None]

    def save(self, rows: list[QueueRow]) -> None:
        write_rows(self._fs, self._queue, [r.to_json() for r in rows])

    def reviewed(self) -> list[dict[str, Any]]:
        return read_rows(self._fs, self._reviewed)

    def save_reviewed(self, rows: list[dict[str, Any]]) -> None:
        write_rows(self._fs, self._reviewed, rows)
