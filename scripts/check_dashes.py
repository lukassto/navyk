# SPDX-License-Identifier: MIT
"""Fails when a text file has an em dash or a spaced en dash. Same rule as the Vale style."""

import re
import sys
from pathlib import Path

from scripts._walk import iter_files, repo_root

TEXT_SUFFIXES = frozenset({".md", ".txt", ".yml", ".yaml", ".json", ".toml", ".py", ".sh"})
# Generated or third-party text, and the Vale rule that names the characters it forbids.
SKIP_FILES = frozenset({"CHANGELOG.md", "uv.lock", "Dashes.yml"})
PATTERN = re.compile(f"{chr(0x2014)}|\\s{chr(0x2013)}\\s")


def find_hits(root: Path) -> list[str]:
    hits: list[str] = []
    for path in iter_files(root, TEXT_SUFFIXES):
        if path.name in SKIP_FILES:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        hits.extend(
            f"{path.relative_to(root)}:{number}"
            for number, line in enumerate(lines, start=1)
            if PATTERN.search(line)
        )
    return hits


def main(root: Path | None = None) -> int:
    hits = find_hits(root or repo_root())
    if hits:
        print("Em dash or spaced en dash found. Use a colon or a comma.", file=sys.stderr)
        print("\n".join(hits), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
