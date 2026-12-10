# SPDX-License-Identifier: MIT
"""File modes navyk asks the file system port for. The process umask can only take bits away."""

PRIVATE_FILE = 0o600  # navyk's own state: only the owner reads or writes it
PRIVATE_DIR = 0o700
SHARED_FILE = 0o644  # skills and memory in a project: normal files, never writable by others
SHARED_DIR = 0o755
_WRITABLE_BY_OTHERS = 0o022


def folder_mode(file_mode: int) -> int:
    """The mode of a folder that holds files of this mode: every read bit gets its search bit."""
    return file_mode | ((file_mode & 0o444) >> 2)


def too_open(mode: int) -> bool:
    """True when the group or the world may write to it."""
    return bool(mode & _WRITABLE_BY_OTHERS)
