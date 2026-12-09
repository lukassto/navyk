# SPDX-License-Identifier: MIT
"""Fails when a file holds an invisible or bidirectional control character."""

import sys
import unicodedata
from pathlib import Path

from scripts._walk import iter_files, repo_root

TEXT_SUFFIXES = frozenset({".md", ".txt", ".yml", ".yaml", ".json", ".toml", ".py", ".sh"})
SKIP_FILES = frozenset({"uv.lock"})
# Characters allowed in text files although they are control or format characters.
ALLOWED = frozenset({"\n", "\t", "\r"})
# Format characters (category Cf) and the line and paragraph separators are invisible.
FORBIDDEN_CATEGORIES = frozenset({"Cf", "Zl", "Zp", "Cc"})


def find_hits(root: Path) -> list[str]:
    hits: list[str] = []
    for path in iter_files(root, TEXT_SUFFIXES):
        if path.name in SKIP_FILES:
            continue
        text = path.read_text(encoding="utf-8")
        hits.extend(
            f"{path.relative_to(root)}:{number}: U+{ord(char):04X}"
            for number, line in enumerate(text.splitlines(), start=1)
            for char in line
            if char not in ALLOWED and unicodedata.category(char) in FORBIDDEN_CATEGORIES
        )
    return hits


def main(root: Path | None = None) -> int:
    hits = find_hits(root or repo_root())
    if hits:
        print("Invisible or bidirectional character found. Write it as an escape.", file=sys.stderr)
        print("\n".join(hits), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
