# SPDX-License-Identifier: MIT
"""An in-memory file system. Folders exist when a file lies below them."""

from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime

from navyk.ports.errors import PortError


class MemoryFileSystem:
    def __init__(self, now: Callable[[], datetime] | None = None) -> None:
        self.files: dict[str, str] = {}
        self.times: dict[str, datetime] = {}
        self.links: dict[str, str] = {}
        self.dirs: set[str] = set()
        self.broken: set[str] = set()  # path fragments whose writes and reads fail
        self._now = now or (lambda: datetime(2026, 1, 1, tzinfo=UTC))
        self._temp = 0

    def _fails(self, path: str) -> bool:
        return any(fragment in path for fragment in self.broken)

    def exists(self, path: str) -> bool:
        return path in self.files or self.is_dir(path)

    def is_dir(self, path: str) -> bool:
        prefix = path.rstrip("/") + "/"
        return path.rstrip("/") in self.dirs or any(name.startswith(prefix) for name in self.files)

    def is_file(self, path: str) -> bool:
        return path in self.files

    def read_text(self, path: str) -> str:
        if path not in self.files or self._fails(path):
            raise PortError(path)
        return self.files[path]

    def read_lines(self, path: str) -> Iterator[str]:
        return iter(self.read_text(path).splitlines())

    def read_tail(self, path: str, max_bytes: int) -> str:
        data = self.read_text(path).encode("utf-8")
        return data[max(0, len(data) - max_bytes) :].decode("utf-8", errors="replace")

    def write_text(self, path: str, text: str) -> None:
        if self._fails(path):
            raise PortError(path)
        self.files[path] = text
        self.times[path] = self._now()

    def create_exclusive(self, path: str, text: str) -> bool:
        if self._fails(path):
            raise PortError(path)
        if path in self.files:
            return False
        self.write_text(path, text)
        return True

    def append_text(self, path: str, text: str) -> None:
        if self._fails(path):
            raise PortError(path)
        self.write_text(path, self.files.get(path, "") + text)

    def list_dir(self, path: str) -> list[str]:
        prefix = path.rstrip("/") + "/"
        return sorted({n[len(prefix) :].split("/")[0] for n in self.files if n.startswith(prefix)})

    def walk_files(self, path: str) -> list[str]:
        prefix = path.rstrip("/") + "/"
        return sorted(n[len(prefix) :] for n in self.files if n.startswith(prefix))

    def move(self, source: str, target: str) -> None:
        if self._fails(target):
            raise PortError(target)
        moved = {n: t for n, t in self.files.items() if n == source or n.startswith(source + "/")}
        if not moved:
            raise PortError(source)
        for name, text in moved.items():
            del self.files[name]
            self.files[target + name[len(source) :]] = text
            if name in self.times:
                self.times[target + name[len(source) :]] = self.times.pop(name)

    def remove(self, path: str) -> None:
        self.files.pop(path, None)

    def modified(self, path: str) -> datetime | None:
        return self.times.get(path) if path in self.files else None

    def size(self, path: str) -> int | None:
        return len(self.files[path].encode("utf-8")) if path in self.files else None

    def make_dir(self, path: str) -> None:
        if self._fails(path):
            raise PortError(path)
        self.dirs.add(path.rstrip("/"))

    def resolve(self, path: str) -> str:
        return self.links.get(path, path)

    def copy_tree(self, source: str, target: str, skip: Sequence[str]) -> None:
        for name, text in list(self.files.items()):
            if name.startswith(source + "/") and name[len(source) + 1 :].split("/")[0] not in skip:
                self.files[target + name[len(source) :]] = text

    def make_temp_dir(self, prefix: str) -> str:
        self._temp += 1
        return f"/tmp/{prefix}{self._temp}"  # noqa: S108 - an in-memory path, nothing is created

    def remove_tree(self, path: str) -> None:
        for name in [n for n in self.files if n.startswith(path + "/")]:
            del self.files[name]
