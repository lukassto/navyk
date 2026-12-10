# SPDX-License-Identifier: MIT
"""JSON Lines files on the file system port: tolerant reads, atomic rewrites, safe appends."""

import json
import re
from typing import Any

from navyk.core.modes import PRIVATE_FILE
from navyk.ports.errors import PortError
from navyk.ports.filesystem import FileSystem

# The id at the start of a row, for a row too damaged to parse (a write cut off in the middle).
_LEADING_ID = re.compile(r'\s*\{\s*"id"\s*:\s*(\d+)')


def _lines(fs: FileSystem, path: str) -> list[str]:
    # Only "\n" ends a row. `splitlines` also splits at U+2028, U+0085 and others, which JSON
    # leaves unescaped inside a string, so it would cut a valid row in two and lose it.
    return fs.read_text(path).split("\n") if fs.is_file(path) else []


def read_rows(fs: FileSystem, path: str) -> list[dict[str, Any]]:
    """Valid rows only. A damaged line is skipped, never fatal."""
    rows: list[dict[str, Any]] = []
    for line in _lines(fs, path):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def highest_id(fs: FileSystem, path: str) -> int:
    """The largest `id` in the file, also one that only survives at the start of a damaged line.

    A row cut off by a crash may already have been acted on, so its id must not be handed out again.
    """
    found = 0
    for line in _lines(fs, path):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            torn = _LEADING_ID.match(line)
            found = max(found, int(torn.group(1))) if torn else found
            continue
        if isinstance(row, dict):
            try:
                found = max(found, int(row.get("id", 0)))
            except (TypeError, ValueError):
                continue
    return found


def write_rows(fs: FileSystem, path: str, rows: list[dict[str, Any]]) -> None:
    fs.write_text(
        path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), PRIVATE_FILE
    )


def line_break_needed(fs: FileSystem, path: str) -> str:
    """A newline when the file does not end in one, else an empty string.

    After a crash in the middle of a write the last line has no end. A row appended as it is
    would be glued onto it, and both would be unreadable.
    """
    if not fs.size(path):
        return ""
    try:
        return "" if fs.read_tail(path, 1).endswith("\n") else "\n"
    except PortError:
        return ""  # the append reports the real problem


def append_row(fs: FileSystem, path: str, row: dict[str, Any]) -> None:
    """Appends one row on a line of its own, in a single write."""
    fs.append_text(
        path, line_break_needed(fs, path) + json.dumps(row, ensure_ascii=False) + "\n", PRIVATE_FILE
    )
