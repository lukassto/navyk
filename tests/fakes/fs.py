# SPDX-License-Identifier: MIT
"""An in-memory file system. Folders exist when a file lies below them."""

from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime

from navyk.core.modes import SHARED_FILE, folder_mode, too_open
from navyk.ports.errors import PortError

_PRIVATE_MASK = 0o077


class MemoryFileSystem:
    def __init__(self, now: Callable[[], datetime] | None = None) -> None:
        self.files: dict[str, str] = {}
        self.times: dict[str, datetime] = {}
        self.links: dict[str, str] = {}
        self.dirs: set[str] = set()
        self.file_modes: dict[str, int] = {}  # the mode every file was created or kept with
        self.dir_modes: dict[str, int] = {}  # the mode of every folder a call made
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

    def _make_parents(self, path: str, mode: int) -> None:
        """Records the folders above `path` that no call made yet, like the real adapter."""
        parts = path.rstrip("/").split("/")[:-1]
        for end in range(1, len(parts) + 1):
            folder = "/".join(parts[:end]) or "/"
            self.dir_modes.setdefault(folder, mode)

    def write_text(self, path: str, text: str, mode: int = SHARED_FILE) -> None:
        if self._fails(path):
            raise PortError(path)
        self._make_parents(path, folder_mode(mode))
        old = self.file_modes.get(path)
        keep = old is not None and bool(mode & _PRIVATE_MASK)
        self.file_modes[path] = (old & ~0o022 if old is not None else mode) if keep else mode
        self.files[path] = text
        self.times[path] = self._now()

    def create_exclusive(self, path: str, text: str, mode: int = SHARED_FILE) -> bool:
        if self._fails(path):
            raise PortError(path)
        if path in self.files:
            return False
        self.write_text(path, text, mode)
        return True

    def append_text(self, path: str, text: str, mode: int = SHARED_FILE) -> None:
        if self._fails(path):
            raise PortError(path)
        old = self.file_modes.get(path)
        self.write_text(path, self.files.get(path, "") + text, mode)
        if old is not None:
            self.file_modes[path] = old  # appending never changes the mode of a file

    def list_dir(self, path: str) -> list[str]:
        prefix = path.rstrip("/") + "/"
        return sorted({n[len(prefix) :].split("/")[0] for n in self.files if n.startswith(prefix)})

    def walk_files(self, path: str) -> list[str]:
        prefix = path.rstrip("/") + "/"
        return sorted(n[len(prefix) :] for n in self.files if n.startswith(prefix))

    def move(self, source: str, target: str, folder_mode: int = 0o755) -> None:
        if self._fails(target):
            raise PortError(target)
        self._make_parents(target, folder_mode)
        moved = {n: t for n, t in self.files.items() if n == source or n.startswith(source + "/")}
        if not moved:
            raise PortError(source)
        for name, text in moved.items():
            del self.files[name]
            self.files[target + name[len(source) :]] = text
            if name in self.file_modes:
                self.file_modes[target + name[len(source) :]] = self.file_modes.pop(name)
            if name in self.times:
                self.times[target + name[len(source) :]] = self.times.pop(name)

    def remove(self, path: str) -> None:
        self.files.pop(path, None)
        self.file_modes.pop(path, None)

    def modified(self, path: str) -> datetime | None:
        return self.times.get(path) if path in self.files else None

    def size(self, path: str) -> int | None:
        return len(self.files[path].encode("utf-8")) if path in self.files else None

    def make_dir(self, path: str, mode: int = 0o755) -> None:
        if self._fails(path):
            raise PortError(path)
        self._make_parents(path.rstrip("/") + "/x", mode)
        self.dir_modes.setdefault(path.rstrip("/"), mode)
        self.dirs.add(path.rstrip("/"))

    def mode_of(self, path: str) -> int | None:
        return self.file_modes.get(path) if path in self.files else self.dir_modes.get(path)

    def set_mode(self, path: str, mode: int) -> None:
        if path in self.files:
            self.file_modes[path] = mode
        else:
            self.dir_modes[path] = mode

    def open_paths(self) -> list[str]:
        """Files and folders that the group or the world may write to."""
        modes = {**self.dir_modes, **self.file_modes}
        return sorted(p for p, m in modes.items() if too_open(m))

    def resolve(self, path: str) -> str:
        return self.links.get(path, path)

    def copy_tree(self, source: str, target: str, skip: Sequence[str]) -> None:
        for name, text in list(self.files.items()):
            if name.startswith(source + "/") and name[len(source) + 1 :].split("/")[0] not in skip:
                self.files[target + name[len(source) :]] = text
                self.file_modes.setdefault(target + name[len(source) :], SHARED_FILE)

    def make_temp_dir(self, prefix: str) -> str:
        self._temp += 1
        return f"/tmp/{prefix}{self._temp}"  # noqa: S108 - an in-memory path, nothing is created

    def remove_tree(self, path: str) -> None:
        for name in [n for n in self.files if n.startswith(path + "/")]:
            del self.files[name]
