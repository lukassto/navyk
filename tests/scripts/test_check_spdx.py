# SPDX-License-Identifier: MIT
from pathlib import Path

from scripts import check_spdx

HEADER = "# SPDX-License-Identifier: MIT\n"
PORTIONS = "# Portions adapted from Example Project (MIT), see THIRD_PARTY_NOTICES.md\n"


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_accepts_header_and_shebang_then_header(tmp_path: Path) -> None:
    write(tmp_path, "plugin/a.py", HEADER + "x = 1\n")
    write(tmp_path, "scripts/b.py", "#!/usr/bin/env python3\n" + HEADER)
    assert check_spdx.find_problems(tmp_path) == []


def test_reports_missing_and_empty_files(tmp_path: Path) -> None:
    write(tmp_path, "plugin/a.py", "x = 1\n")
    write(tmp_path, "tests/b.py", "")
    assert check_spdx.find_problems(tmp_path) == [
        "plugin/a.py: missing '# SPDX-License-Identifier: MIT'",
        "tests/b.py: missing '# SPDX-License-Identifier: MIT'",
    ]


def test_accepts_adapted_portions_with_a_notice_section(tmp_path: Path) -> None:
    write(tmp_path, "THIRD_PARTY_NOTICES.md", "# Notices\n\n## Example Project\n")
    write(tmp_path, "plugin/a.py", HEADER + PORTIONS + "x = 1\n")
    assert check_spdx.find_problems(tmp_path) == []


def test_rejects_adapted_portions_without_a_notice_section(tmp_path: Path) -> None:
    write(tmp_path, "plugin/a.py", HEADER + PORTIONS)
    assert check_spdx.find_problems(tmp_path) == [
        "plugin/a.py: no section for 'Example Project' in THIRD_PARTY_NOTICES.md"
    ]


def test_rejects_a_copyleft_or_malformed_portions_line(tmp_path: Path) -> None:
    write(tmp_path, "plugin/a.py", HEADER + "# Portions adapted from X (GPL-3.0), see nothing\n")
    assert check_spdx.find_problems(tmp_path) == [
        "plugin/a.py: malformed 'Portions adapted from' line"
    ]


def test_main_returns_exit_code(tmp_path: Path) -> None:
    assert check_spdx.main(tmp_path) == 0
    write(tmp_path, "plugin/a.py", "x = 1\n")
    assert check_spdx.main(tmp_path) == 1
