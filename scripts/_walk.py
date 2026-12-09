# SPDX-License-Identifier: MIT
"""Walks the repository the way every check needs: tracked-style files, no tool caches."""

from collections.abc import Iterator
from pathlib import Path

SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        "htmlcov",
        "dist",
        "build",
        "LICENSES",
        ".claude",  # Agent checkouts (.claude/worktrees/) are not part of the tree.
    }
)


def iter_files(root: Path, suffixes: frozenset[str]) -> Iterator[Path]:
    """Yields the files under root with one of the suffixes, in sorted order."""
    for path in sorted(root.iterdir()):
        if path.is_dir():
            if path.name not in SKIP_DIRS:
                yield from iter_files(path, suffixes)
        elif path.suffix in suffixes:
            yield path


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent
