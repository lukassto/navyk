# SPDX-License-Identifier: MIT
"""A ledger that announces what it records, so every writer path is covered in one place."""

from navyk.app.notify import Notifier
from navyk.ports.ledger import Entry, Ledger


class NotifyingLedger:
    def __init__(self, inner: Ledger, notifier: Notifier) -> None:
        self._inner = inner
        self._notifier = notifier

    def append(self, entry: Entry) -> int:
        recorded = self._inner.append(entry)
        self._notifier.ledger_entry(entry)
        return recorded

    def next_id(self) -> int:
        return self._inner.next_id()

    def entries(self) -> list[Entry]:
        return self._inner.entries()
