# SPDX-License-Identifier: MIT
"""The logs folder: byte caps with rotation, a folder budget and an age limit."""

from collections.abc import Callable, Sequence
from datetime import datetime

from navyk.adapters.jsonl import line_break_needed
from navyk.core.logpolicy import (
    LogFile,
    LogLimits,
    base_name,
    doomed,
    is_rotated,
    needs_rotation,
    rotation_names,
    tail,
    truncate,
)
from navyk.core.modes import PRIVATE_DIR, PRIVATE_FILE
from navyk.core.paths import join
from navyk.ports.errors import PortError
from navyk.ports.filesystem import FileSystem
from navyk.ports.logs import LogUsage


class BoundedLogs:
    def __init__(
        self,
        fs: FileSystem,
        folder: str,
        limits: LogLimits,
        live: Sequence[str],
        marker: str,
        now: Callable[[], datetime],
    ) -> None:
        self._fs = fs
        self._folder = folder
        self._limits = limits
        self._live = tuple(live)
        self._marker = marker
        self._now = now

    def _path(self, name: str) -> str:
        return join(self._folder, name)

    def _rotate(self, name: str) -> None:
        self._fs.remove(self._path(f"{name}.{self._limits.keep}"))
        for source, target in rotation_names(name, self._limits.keep):
            if self._fs.is_file(self._path(source)):
                self._fs.move(self._path(source), self._path(target), PRIVATE_DIR)
        if self._limits.keep == 0:
            self._fs.remove(self._path(name))

    def append(self, name: str, text: str) -> None:
        text = truncate(text, self._limits.max_bytes, self._marker)
        try:
            size = self._fs.size(self._path(name)) or 0
            if needs_rotation(size, len(text.encode("utf-8")), self._limits):
                self._rotate(name)
            # A cut-off last line must not swallow this one, see `line_break_needed`.
            path = self._path(name)
            self._fs.append_text(path, line_break_needed(self._fs, path) + text, PRIVATE_FILE)
        except PortError:
            return  # a full disk must not turn a log line into a failed pass

    def write(self, name: str, text: str) -> None:
        try:
            clipped = truncate(text, self._limits.capture_bytes, self._marker)
            self._fs.write_text(self._path(name), clipped, PRIVATE_FILE)
        except PortError:
            return

    def read(self, name: str) -> str:
        names = [f"{name}.{i}" for i in range(self._limits.keep, 0, -1)] + [name]
        found = [n for n in names if self._fs.is_file(self._path(n))]
        try:
            return "".join(self._fs.read_text(self._path(n)) for n in found)
        except PortError:
            return ""

    def _files(self) -> list[LogFile]:
        now = self._now()
        files: list[LogFile] = []
        for name in self._fs.list_dir(self._folder):
            path = self._path(name)
            if not self._fs.is_file(path):
                continue
            stamp = self._fs.modified(path)
            age = (now - stamp).total_seconds() if stamp else 0.0
            files.append(LogFile(name, self._fs.size(path) or 0, age))
        return files

    def _clip_oversized(self, files: list[LogFile]) -> None:
        """A per-pass log written by a detached process is cut to its last bytes at the cap."""
        for f in files:
            if f.size > self._limits.max_bytes and base_name(f.name) not in self._live:
                try:
                    text = self._fs.read_text(self._path(f.name))
                    clipped = tail(text, self._limits.max_bytes, self._marker)
                    self._fs.write_text(self._path(f.name), clipped, PRIVATE_FILE)
                except PortError:
                    continue

    def prune(self) -> int:
        self._clip_oversized(self._files())
        files = self._files()
        live = [f.name for f in files if base_name(f.name) in self._live and not is_rotated(f.name)]
        gone = doomed(files, live, self._limits)
        for name in gone:
            try:
                self._fs.remove(self._path(name))
            except PortError:
                continue
        return len(gone)

    def usage(self) -> LogUsage:
        files = self._files()
        return LogUsage(sum(f.size for f in files), len(files), self._limits.budget_bytes)
