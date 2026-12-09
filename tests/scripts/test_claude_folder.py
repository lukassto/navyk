# SPDX-License-Identifier: MIT
"""Agent checkouts live in .claude/worktrees/ and must never fail the owner's gates."""

import tomllib
from pathlib import Path

from scripts import check_chars, check_dashes, check_links, check_spdx, check_standards
from scripts._walk import repo_root

STANDARDS = """[tool.navyk-standards]
roots = ["plugin", "tests"]
max-file-lines = 300
max-test-file-lines = 450
max-function-lines = 80
forbidden-comment-words = []
literal-roots = []
literal-allow = []
"""
BIDI = chr(0x202E)
EM = chr(0x2014)


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def broken_checkout(root: Path) -> None:
    base = ".claude/worktrees/x/"
    write(root, base + "NOTES.md", f"one {EM} two\n[x](missing.md)\n")
    write(root, base + "docs/a.md", f"one {EM} two\n[x](missing.md)\n")
    write(root, base + "plugin/a.py", f"x = 1  # {BIDI}\n")
    write(root, base + "tests/b.py", "x = 1\n" * 500)
    write(root, "plugin/.claude/worktrees/y/c.py", "x = 1\n" * 500)
    write(root, "docs/.claude/worktrees/y/d.md", f"one {EM} two\n[x](missing.md)\n")


def test_walking_checks_ignore_the_claude_folder(tmp_path: Path) -> None:
    broken_checkout(tmp_path)
    write(tmp_path, "pyproject.toml", STANDARDS)
    assert check_dashes.find_hits(tmp_path) == []
    assert check_chars.find_hits(tmp_path) == []
    assert check_links.find_problems(tmp_path) == []
    assert check_spdx.find_problems(tmp_path) == []
    assert check_standards.find_problems(tmp_path) == []


def test_ruff_excludes_the_claude_folder() -> None:
    config = tomllib.loads((repo_root() / "pyproject.toml").read_text(encoding="utf-8"))
    assert ".claude" in config["tool"]["ruff"]["extend-exclude"]
