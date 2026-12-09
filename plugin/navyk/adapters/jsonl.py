# SPDX-License-Identifier: MIT
"""JSON Lines files on the file system port: tolerant reads, atomic rewrites."""

import json
from typing import Any

from navyk.ports.filesystem import FileSystem


def read_rows(fs: FileSystem, path: str) -> list[dict[str, Any]]:
    """Valid rows only. A damaged line is skipped, never fatal."""
    if not fs.is_file(path):
        return []
    rows: list[dict[str, Any]] = []
    # Only "\n" ends a row. `splitlines` also splits at U+2028, U+0085 and others, which JSON
    # leaves unescaped inside a string, so it would cut a valid row in two and lose it.
    for line in fs.read_text(path).split("\n"):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def write_rows(fs: FileSystem, path: str, rows: list[dict[str, Any]]) -> None:
    fs.write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def append_row(fs: FileSystem, path: str, row: dict[str, Any]) -> None:
    fs.append_text(path, json.dumps(row, ensure_ascii=False) + "\n")
