# SPDX-License-Identifier: MIT
"""The ledger as a JSON Lines file that is only ever appended to."""

from navyk.adapters.filelock import exclusive
from navyk.adapters.jsonl import append_row, read_rows
from navyk.ports.errors import PortError
from navyk.ports.filesystem import FileSystem
from navyk.ports.ledger import Entry

_LOCK_SUFFIX = ".lock"


class JsonlLedger:
    def __init__(self, fs: FileSystem, path: str) -> None:
        self._fs = fs
        self._path = path

    def entries(self) -> list[Entry]:
        return read_rows(self._fs, self._path)

    def next_id(self) -> int:
        return max((int(e.get("id", 0)) for e in self.entries()), default=0) + 1

    def append(self, entry: Entry) -> int:
        """Reads the last id and writes the row under one lock, so processes never share an id."""
        try:
            with exclusive(self._path + _LOCK_SUFFIX):
                entry_id = self.next_id()
                append_row(self._fs, self._path, {"id": entry_id, **entry})
        except OSError as error:
            raise PortError(str(error)) from error
        return entry_id
