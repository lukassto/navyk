# SPDX-License-Identifier: MIT
"""Fails when a pull request body or one of its commit messages carries an attribution footer.

The workflow `pr-title` passes the body in PR_BODY, the author in PR_AUTHOR and the head branch
in PR_HEAD_REF, and writes the commit messages to a file given as the only argument.
Run: PR_BODY=... python3 -I scripts/check_attribution.py commits.txt
"""

import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

ROBOT = "\U0001f916"
FORBIDDEN = re.compile(
    rf"generated with|{ROBOT}|claude\.com/claude-code|co-authored-by|signed-off-by",
    re.IGNORECASE,
)
# release-please writes a robot emoji and "Created releases" into its pull request bodies, and
# it opens them as the default token's bot from branches named release-please--.
EXEMPT_AUTHORS = frozenset({"github-actions[bot]"})
EXEMPT_BRANCH_PREFIX = "release-please--"


def is_exempt(author: str, head_ref: str) -> bool:
    return author in EXEMPT_AUTHORS or head_ref.startswith(EXEMPT_BRANCH_PREFIX)


def find_hits(label: str, text: str) -> list[str]:
    return [
        f"{label}:{number}: {line.strip()}"
        for number, line in enumerate(text.splitlines(), start=1)
        if FORBIDDEN.search(line)
    ]


def check(body: str, commits: str, author: str, head_ref: str) -> list[str]:
    if is_exempt(author, head_ref):
        return []
    return find_hits("pull request body", body) + find_hits("commit messages", commits)


def main(argv: list[str], env: Mapping[str, str] | None = None) -> int:
    values = os.environ if env is None else env
    commits = Path(argv[0]).read_text(encoding="utf-8") if argv else ""
    hits = check(
        values.get("PR_BODY", ""),
        commits,
        values.get("PR_AUTHOR", ""),
        values.get("PR_HEAD_REF", ""),
    )
    if hits:
        print(
            "Attribution footers are not allowed in this repository (Generated with, robot emoji,\n"
            "Co-Authored-By, Signed-off-by). Remove these lines from the pull request body or\n"
            "reword the commit, then the check runs again:",
            file=sys.stderr,
        )
        print("\n".join(hits), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
