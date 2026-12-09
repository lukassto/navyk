# SPDX-License-Identifier: MIT
"""The notification channel: rows that the Claude Code mod of the plugin reads and shows.

Python only appends, the mod only reads and keeps its own marker of what it showed, so the two
never write the same file. The file lives in the logs folder and rotates like every other log.
"""

from navyk.core import notify
from navyk.core.settings import Settings
from navyk.ports.clock import Clock
from navyk.ports.ledger import Entry
from navyk.ports.logs import LogStore

_MS = 1000


class Notifier:
    def __init__(self, logs: LogStore, clock: Clock, settings: Settings) -> None:
        self._logs = logs
        self._clock = clock
        self._settings = settings

    def _wanted(self, kind: str) -> bool:
        s = self._settings
        return s.flag("notify.enabled") and kind in s.words("notify.kinds")

    def emit(self, kind: str, name: str, source: str = "", code: str = "") -> None:
        """Appends one row. A notification never fails the write it announces."""
        if not self._wanted(kind):
            return
        s = self._settings
        file = s.string("files.notifications")
        now = int(self._clock.now().timestamp() * _MS)
        stamp = max(now, notify.last_stamp(self._logs.read(file)) + 1)
        limit = s.number("notify.name_max")
        self._logs.append(file, notify.row_text(stamp, kind, name, source, code, limit))

    def ledger_entry(self, entry: Entry) -> None:
        kind = notify.kind_of(entry)
        if kind is not None:
            self.emit(kind, str(entry.get("label", "")), str(entry.get("source", "")))

    def problem(self, code: str, stage: str, subject: str) -> None:
        """A problem that needs attention. A refused proposal is routine and stays quiet."""
        if stage not in self._settings.words("notify.quiet_stages"):
            self.emit(notify.PROBLEM, subject, "", code)
