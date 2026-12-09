# SPDX-License-Identifier: MIT
from pathlib import Path

from scripts import check_dashes

EM = chr(0x2014)
EN = chr(0x2013)


def test_flags_em_dash_and_spaced_en_dash(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text(f"one {EM} two\n", encoding="utf-8")
    (tmp_path / "b.md").write_text(f"fine\none {EN} two\n", encoding="utf-8")
    assert check_dashes.find_hits(tmp_path) == ["a.md:1", "b.md:2"]


def test_allows_unspaced_en_dash_ranges(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text(f"pages 3{EN}5\n", encoding="utf-8")
    assert check_dashes.find_hits(tmp_path) == []


def test_skips_generated_files_and_caches(tmp_path: Path) -> None:
    (tmp_path / "CHANGELOG.md").write_text(EM, encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "x.md").write_text(EM, encoding="utf-8")
    assert check_dashes.find_hits(tmp_path) == []


def test_main_returns_exit_code(tmp_path: Path, capsys: object) -> None:
    assert check_dashes.main(tmp_path) == 0
    (tmp_path / "a.md").write_text(EM, encoding="utf-8")
    assert check_dashes.main(tmp_path) == 1
    assert capsys is not None
