# SPDX-License-Identifier: MIT
"""Port: the file system. Paths are strings, absolute, with `/` separators."""

from collections.abc import Iterator, Sequence
from datetime import datetime
from typing import Protocol


class FileSystem(Protocol):
    def exists(self, path: str) -> bool: ...

    def is_dir(self, path: str) -> bool: ...

    def is_file(self, path: str) -> bool: ...

    def read_text(self, path: str) -> str:
        """Reads a UTF-8 file. Raises PortError when it cannot."""
        ...

    def read_lines(self, path: str) -> Iterator[str]:
        """Reads a UTF-8 file one line at a time, so a huge file is never held whole.

        Raises PortError when it cannot open the file or while it reads.
        """
        ...

    def read_tail(self, path: str, max_bytes: int) -> str:
        """The last `max_bytes` bytes of a file as text, so a huge file is never read whole.

        The text may start inside a character or a line. Raises PortError when it cannot read.
        """
        ...

    def write_text(self, path: str, text: str, mode: int) -> None:
        """Writes atomically and creates missing parent folders. Raises PortError.

        `mode` is the mode of a new file and of the folders made for it (see `core.modes`), the
        umask can only narrow it. An existing file keeps its mode unless `mode` is private.
        """
        ...

    def create_exclusive(self, path: str, text: str, mode: int) -> bool:
        """Creates a file only if none exists, in one step. False if it exists. Raises PortError."""
        ...

    def append_text(self, path: str, text: str, mode: int) -> None:
        """Appends to a file, creating it and its folders with `mode`. Raises PortError."""
        ...

    def list_dir(self, path: str) -> list[str]:
        """The sorted names in a folder, or an empty list when it does not exist."""
        ...

    def walk_files(self, path: str) -> list[str]:
        """The sorted regular files below a folder, relative to it. Symbolic links are left out."""
        ...

    def move(self, source: str, target: str, folder_mode: int) -> None:
        """Moves a file or folder and creates the parent of the target with `folder_mode`.

        Raises PortError.
        """
        ...

    def remove(self, path: str) -> None:
        """Removes a file. Missing files are fine. Raises PortError."""
        ...

    def modified(self, path: str) -> datetime | None: ...

    def size(self, path: str) -> int | None:
        """The size of a file in bytes, or None when it does not exist."""
        ...

    def make_dir(self, path: str, mode: int) -> None:
        """Creates a folder and its missing parents with `mode`. Existing ones are fine.

        Raises PortError.
        """
        ...

    def mode_of(self, path: str) -> int | None:
        """The permission bits of a file or folder, or None when it does not exist."""
        ...

    def set_mode(self, path: str, mode: int) -> None:
        """Sets the permission bits of an existing file or folder. Raises PortError."""
        ...

    def resolve(self, path: str) -> str:
        """The absolute path with symbolic links followed."""
        ...

    def copy_tree(self, source: str, target: str, skip: Sequence[str]) -> None:
        """Copies a folder, leaving out top-level names in `skip`. Raises PortError."""
        ...

    def make_temp_dir(self, prefix: str) -> str: ...

    def remove_tree(self, path: str) -> None:
        """Removes a scratch folder made by `make_temp_dir`. Never used on skills or the archive."""
        ...
