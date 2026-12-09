# SPDX-License-Identifier: MIT
"""Fails when a Python source file does not start with the SPDX licence header.

A file with adapted portions has a second line, `# Portions adapted from <project> (<licence>),
see THIRD_PARTY_NOTICES.md`. The licence must be permissive and the project must have a section
in THIRD_PARTY_NOTICES.md.
"""

import re
import sys
from pathlib import Path

from scripts._walk import iter_files, repo_root

HEADER = "# SPDX-License-Identifier: MIT"
ROOTS = ("plugin", "scripts", "tests")
NOTICES = "THIRD_PARTY_NOTICES.md"
PORTIONS = re.compile(
    r"^# Portions adapted from (?P<project>.+) \((?P<licence>MIT|Apache-2\.0|BSD-[23]-Clause)\), "
    r"see THIRD_PARTY_NOTICES\.md$"
)
PORTIONS_PREFIX = "# Portions adapted from"


def notice_projects(root: Path) -> set[str]:
    """The project names that have a `## <name>` section in THIRD_PARTY_NOTICES.md."""
    path = root / NOTICES
    if not path.is_file():
        return set()
    lines = path.read_text(encoding="utf-8").splitlines()
    return {line.removeprefix("## ").strip() for line in lines if line.startswith("## ")}


def problems_in(rel: str, lines: list[str], projects: set[str]) -> list[str]:
    # A shebang line may come first so the file stays executable.
    body = lines[1:] if lines and lines[0].startswith("#!") else lines
    if not body or body[0] != HEADER:
        return [f"{rel}: missing '{HEADER}'"]
    if not body[1:2] or not body[1].startswith(PORTIONS_PREFIX):
        return []
    match = PORTIONS.match(body[1])
    if match is None:
        return [f"{rel}: malformed 'Portions adapted from' line"]
    project = match.group("project")
    if not any(section.startswith(project) for section in projects):
        return [f"{rel}: no section for '{project}' in {NOTICES}"]
    return []


def find_problems(root: Path) -> list[str]:
    projects = notice_projects(root)
    problems: list[str] = []
    for name in ROOTS:
        base = root / name
        if not base.is_dir():
            continue
        for path in iter_files(base, frozenset({".py"})):
            lines = path.read_text(encoding="utf-8").splitlines()
            problems.extend(problems_in(path.relative_to(root).as_posix(), lines, projects))
    return problems


def main(root: Path | None = None) -> int:
    problems = find_problems(root or repo_root())
    if problems:
        print("SPDX header problems:", file=sys.stderr)
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
