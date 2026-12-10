# SPDX-License-Identifier: MIT
"""The recommended deny rule names the owner code file only.

A rule on the whole navyk folder blocks the background reviewer's digest read, so every review
fails. These tests keep that rule out of the docs.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER_RULE = re.compile(r"(Read|Edit)\([^)\n]*navyk/\*\*\)")


def _documents() -> list[Path]:
    found = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    return [path for path in found if path.is_file()]


def test_no_document_recommends_a_deny_rule_on_the_whole_folder() -> None:
    bad = [p for p in _documents() if FOLDER_RULE.search(p.read_text("utf-8"))]
    assert bad == []


def test_install_page_names_the_codes_file_rule() -> None:
    text = (ROOT / "docs/how-to/install.md").read_text("utf-8")
    assert '"Read(~/.claude/navyk/owner-codes.json)"' in text
    assert '"Edit(~/.claude/navyk/owner-codes.json)"' in text
