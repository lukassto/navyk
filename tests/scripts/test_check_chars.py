# SPDX-License-Identifier: MIT
from pathlib import Path

from scripts import check_chars


def test_flags_zero_width_and_bidi_characters(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("ok\nbad" + chr(0x200B) + "\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("x = 1" + chr(0x202E) + "\n", encoding="utf-8")
    assert check_chars.find_hits(tmp_path) == ["a.md:2: U+200B", "b.py:1: U+202E"]


def test_allows_tabs_and_normal_unicode(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("a\tb äö ✓\n", encoding="utf-8")
    assert check_chars.find_hits(tmp_path) == []


def test_main_returns_exit_code(tmp_path: Path) -> None:
    assert check_chars.main(tmp_path) == 0
    (tmp_path / "a.md").write_text(chr(0x2066), encoding="utf-8")
    assert check_chars.main(tmp_path) == 1


def test_skips_generated_lock_files(tmp_path: Path) -> None:
    (tmp_path / "uv.lock").write_text(chr(0x200B), encoding="utf-8")
    assert check_chars.find_hits(tmp_path) == []
