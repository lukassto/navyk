# SPDX-License-Identifier: MIT
"""Crash-safe and race-safe file creation: the OS calls behind the file system port."""

import contextlib
import os
import secrets
import stat
from pathlib import Path

_DEFAULT_MODE = 0o666  # the process umask trims it, as for any new file


def _scratch(target: Path) -> Path:
    """A name no other writer uses, in the folder of the target so the rename stays atomic."""
    return target.with_name(f".{target.name}.{os.getpid()}.{secrets.token_hex(6)}.tmp")


def _mode_of(target: Path) -> int:
    try:
        return stat.S_IMODE(target.stat().st_mode)
    except OSError:
        return _DEFAULT_MODE


def _sync_folder(folder: Path) -> None:
    """Makes the rename durable. Not every platform can open a folder, so this is best effort."""
    with contextlib.suppress(OSError):
        descriptor = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def write_atomic(target: Path, text: str) -> None:
    """Writes a unique temporary file, syncs it, then renames it over the target. Raises OSError.

    A reader sees the old file or the whole new one, never half of it. The mode of an existing
    file is kept. A failure removes the temporary file. A symbolic link at the target is replaced
    by the new file, never written through.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = _mode_of(target)
    scratch = _scratch(target)
    done = False
    try:
        descriptor = os.open(scratch, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        scratch.chmod(mode)
        scratch.replace(target)
        done = True
    finally:
        if not done:
            with contextlib.suppress(OSError):
                scratch.unlink(missing_ok=True)
    _sync_folder(target.parent)


def create_exclusive(target: Path, text: str) -> bool:
    """Creates the file only if it does not exist. False when someone else already did."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, _DEFAULT_MODE)
    except FileExistsError:
        return False
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return True
