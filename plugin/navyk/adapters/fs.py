# SPDX-License-Identifier: MIT
"""The real file system. Wraps OS errors in PortError."""

import errno
import shutil
import tempfile
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path

from navyk.adapters import atomic
from navyk.ports.errors import PortError


class LocalFileSystem:
    def exists(self, path: str) -> bool:
        return Path(path).exists()

    def is_dir(self, path: str) -> bool:
        return Path(path).is_dir()

    def is_file(self, path: str) -> bool:
        return Path(path).is_file()

    def read_text(self, path: str) -> str:
        try:
            return Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            raise PortError(str(error)) from error

    def read_lines(self, path: str) -> Iterator[str]:
        try:
            with Path(path).open(encoding="utf-8", errors="replace") as handle:
                yield from handle
        except OSError as error:
            raise PortError(str(error)) from error

    def read_tail(self, path: str, max_bytes: int) -> str:
        try:
            with Path(path).open("rb") as handle:
                handle.seek(0, 2)
                handle.seek(max(0, handle.tell() - max_bytes))
                return handle.read().decode("utf-8", errors="replace")
        except OSError as error:
            raise PortError(str(error)) from error

    def write_text(self, path: str, text: str, mode: int) -> None:
        """Writes through a unique temporary file so a crash never leaves half a skill."""
        try:
            atomic.write_atomic(Path(path), text, mode)
        except OSError as error:
            raise PortError(str(error)) from error

    def create_exclusive(self, path: str, text: str, mode: int) -> bool:
        try:
            return atomic.create_exclusive(Path(path), text, mode)
        except OSError as error:
            raise PortError(str(error)) from error

    def append_text(self, path: str, text: str, mode: int) -> None:
        try:
            atomic.append(Path(path), text, mode)
        except OSError as error:
            raise PortError(str(error)) from error

    def list_dir(self, path: str) -> list[str]:
        folder = Path(path)
        return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []

    def walk_files(self, path: str) -> list[str]:
        base = Path(path)
        found = (p for p in base.rglob("*") if p.is_file() and not p.is_symlink())
        return sorted(p.relative_to(base).as_posix() for p in found)

    def move(self, source: str, target: str, folder_mode: int) -> None:
        try:
            atomic.make_dirs(Path(target).parent, folder_mode)
            try:
                Path(source).rename(target)
            except OSError as error:
                if error.errno != errno.EXDEV:
                    raise
                shutil.move(source, target)  # another device: copy, then delete the source
        except OSError as error:
            raise PortError(str(error)) from error

    def remove(self, path: str) -> None:
        try:
            Path(path).unlink(missing_ok=True)
        except OSError as error:
            raise PortError(str(error)) from error

    def modified(self, path: str) -> datetime | None:
        try:
            return datetime.fromtimestamp(Path(path).stat().st_mtime, UTC)
        except OSError:
            return None

    def size(self, path: str) -> int | None:
        try:
            return Path(path).stat().st_size
        except OSError:
            return None

    def make_dir(self, path: str, mode: int) -> None:
        try:
            atomic.make_dirs(Path(path), mode)
        except OSError as error:
            raise PortError(str(error)) from error

    def mode_of(self, path: str) -> int | None:
        return atomic.mode_of(Path(path))

    def set_mode(self, path: str, mode: int) -> None:
        try:
            Path(path).chmod(mode)
        except OSError as error:
            raise PortError(str(error)) from error

    def resolve(self, path: str) -> str:
        return str(Path(path).expanduser().resolve())

    def copy_tree(self, source: str, target: str, skip: Sequence[str]) -> None:
        try:
            shutil.copytree(source, target, ignore=shutil.ignore_patterns(*skip))
        except OSError as error:
            raise PortError(str(error)) from error

    def make_temp_dir(self, prefix: str) -> str:
        return tempfile.mkdtemp(prefix=prefix)

    def remove_tree(self, path: str) -> None:
        shutil.rmtree(path, ignore_errors=True)
