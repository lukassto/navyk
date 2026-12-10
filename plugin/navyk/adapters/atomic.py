# SPDX-License-Identifier: MIT
"""Crash-safe and race-safe file creation: the OS calls behind the file system port.

Every mode is passed to `os.open` or `os.mkdir`, so the process umask applies and can only take
bits away. The one explicit `fchmod` keeps the mode of a file that is replaced.
"""

import contextlib
import os
import secrets
import stat
from pathlib import Path

from navyk.core.modes import folder_mode

_PRIVATE_MASK = 0o077
_OTHERS_WRITE = 0o022


def make_dirs(folder: Path, mode: int) -> None:
    """Creates the missing folders from the top, each with `mode`. Raises OSError.

    `Path.mkdir(parents=True, mode=...)` applies the mode to the last folder only.
    """
    if folder.is_dir():
        return
    if folder.parent != folder:
        make_dirs(folder.parent, mode)
    with contextlib.suppress(FileExistsError):
        folder.mkdir(mode=mode)


def _scratch(target: Path) -> Path:
    """A name no other writer uses, in the folder of the target so the rename stays atomic."""
    return target.with_name(f".{target.name}.{os.getpid()}.{secrets.token_hex(6)}.tmp")


def _kept_mode(target: Path, mode: int) -> int | None:
    """The mode of the file that is replaced, never writable by others. None: use `mode`."""
    if not mode & _PRIVATE_MASK:
        return None  # a private file is always private, also one that was too open before
    try:
        return stat.S_IMODE(target.stat().st_mode) & ~_OTHERS_WRITE
    except OSError:
        return None


def _sync_folder(folder: Path) -> None:
    """Makes the rename durable. Not every platform can open a folder, so this is best effort."""
    with contextlib.suppress(OSError):
        descriptor = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def write_atomic(target: Path, text: str, mode: int) -> None:
    """Writes a unique temporary file, syncs it, then renames it over the target. Raises OSError.

    A reader sees the old file or the whole new one, never half of it. A failure removes the
    temporary file. A symbolic link at the target is replaced by the new file, never written
    through.
    """
    make_dirs(target.parent, folder_mode(mode))
    kept = _kept_mode(target, mode)
    scratch = _scratch(target)
    done = False
    try:
        descriptor = os.open(scratch, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            if kept is not None:
                os.fchmod(handle.fileno(), kept)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        scratch.replace(target)
        done = True
    finally:
        if not done:
            with contextlib.suppress(OSError):
                scratch.unlink(missing_ok=True)
    _sync_folder(target.parent)


def create_exclusive(target: Path, text: str, mode: int) -> bool:
    """Creates the file only if it does not exist. False when someone else already did."""
    make_dirs(target.parent, folder_mode(mode))
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    except FileExistsError:
        return False
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return True


def append(target: Path, text: str, mode: int) -> None:
    """Appends to the file, creating it with `mode` when it is missing. Raises OSError."""
    make_dirs(target.parent, folder_mode(mode))
    descriptor = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT, mode)
    with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
        handle.write(text)


def mode_of(target: Path) -> int | None:
    try:
        return stat.S_IMODE(target.stat().st_mode)
    except OSError:
        return None
