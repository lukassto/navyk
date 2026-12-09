# SPDX-License-Identifier: MIT
"""Fails when a relative link or anchor in the Markdown docs does not resolve.

External links are not checked here, so a site that is down cannot block a merge. The weekly
links workflow checks them.
"""

import re
import sys
from pathlib import Path

from scripts._walk import iter_files, repo_root

LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
EXTERNAL = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
TOP_LEVEL = ("README.md", "CONTRIBUTING.md", "SECURITY.md", "SUPPORT.md", "AGENTS.md", "llms.txt")


def slug(heading: str) -> str:
    """The anchor GitHub makes from a heading."""
    text = re.sub(r"[`*_]", "", heading).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s", "-", text)


def prose_lines(path: Path) -> list[tuple[int, str]]:
    """The lines outside code fences, with their line numbers."""
    result: list[tuple[int, str]] = []
    in_fence = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            result.append((number, line))
    return result


def anchors(path: Path) -> set[str]:
    found: set[str] = set()
    for _, line in prose_lines(path):
        match = HEADING.match(line)
        if match:
            found.add(slug(match.group(1)))
    return found


def check_file(path: Path, root: Path) -> list[str]:
    problems: list[str] = []
    for number, line in prose_lines(path):
        for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
            if EXTERNAL.match(target):
                continue
            name, _, fragment = target.partition("#")
            destination = path if not name else (path.parent / name).resolve()
            where = f"{path.relative_to(root)}:{number}: {target}"
            if not destination.exists():
                problems.append(f"{where} (no such file)")
            elif fragment and destination.suffix == ".md" and fragment not in anchors(destination):
                problems.append(f"{where} (no such heading)")
    return problems


def find_problems(root: Path) -> list[str]:
    files = [root / name for name in TOP_LEVEL if (root / name).is_file()]
    docs = root / "docs"
    if docs.is_dir():
        files.extend(iter_files(docs, frozenset({".md"})))
    problems: list[str] = []
    for path in files:
        problems.extend(check_file(path, root))
    return problems


def main(root: Path | None = None) -> int:
    problems = find_problems(root or repo_root())
    if problems:
        print("Broken relative links:", file=sys.stderr)
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
