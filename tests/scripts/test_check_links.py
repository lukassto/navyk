# SPDX-License-Identifier: MIT
from pathlib import Path

from scripts import check_links


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_slug_matches_github_anchors() -> None:
    assert check_links.slug("How releases work, `v1`") == "how-releases-work-v1"


def test_accepts_files_and_anchors(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "[a](docs/a.md) [b](docs/a.md#the-heading) [c](#top)\n# Top\n")
    write(tmp_path, "docs/a.md", "# The heading\n[up](../README.md)\n")
    assert check_links.find_problems(tmp_path) == []


def test_reports_missing_files_and_headings(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "[a](docs/none.md)\n[b](docs/a.md#nope)\n")
    write(tmp_path, "docs/a.md", "# Other\n")
    assert check_links.find_problems(tmp_path) == [
        "README.md:1: docs/none.md (no such file)",
        "README.md:2: docs/a.md#nope (no such heading)",
    ]


def test_ignores_external_links_images_and_code(tmp_path: Path) -> None:
    text = "[x](https://example.org/x) ![i](gone.png) `[y](gone.md)`\n```\n[z](gone.md)\n```\n"
    write(tmp_path, "README.md", text)
    assert check_links.find_problems(tmp_path) == []


def test_main_returns_exit_code(tmp_path: Path) -> None:
    assert check_links.main(tmp_path) == 0
    write(tmp_path, "README.md", "[a](gone.md)\n")
    assert check_links.main(tmp_path) == 1
