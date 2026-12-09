# SPDX-License-Identifier: MIT
from pathlib import Path

from scripts import check_standards
from scripts.check_standards import Standards

LIMITS = Standards(
    roots=("plugin", "tests"),
    max_file_lines=10,
    max_test_file_lines=20,
    max_function_lines=4,
    forbidden_comment_words=("todo", "hack"),
    literal_roots=("plugin",),
    literal_allow=frozenset({"plugin/allowed.py"}),
)


def check(rel: str, text: str) -> list[str]:
    return check_standards.check_source(rel, text, LIMITS)


def test_file_size_uses_the_test_limit_for_tests() -> None:
    text = "x = 1\n" * 15
    assert check("plugin/a.py", text) == ["plugin/a.py: 15 lines, limit 10"]
    assert check("tests/a.py", text) == []


def test_function_size_skips_blank_and_comment_lines() -> None:
    short = "def f() -> None:\n    # c\n\n    a = 1\n    b = 2\n"
    long = "def g() -> None:\n    a = 1\n    b = 2\n    c = 3\n    d = 4\n"
    assert check("plugin/a.py", short) == []
    assert check("plugin/a.py", long) == ["plugin/a.py:1: function g has 5 lines, limit 4"]


def test_forbidden_comment_words() -> None:
    flagged = check("plugin/a.py", "x = 1  # TODO later\n")
    assert flagged == ["plugin/a.py:1: forbidden word in comment"]
    assert check("plugin/a.py", 'x = "todo"  # fine\n') == []
    assert check("plugin/a.py", "# whack\n") == []


def test_hardcoded_literals_are_flagged() -> None:
    text = 'a = "http://example.org"\nb = "localhost"\nc = "10.0.0.1"\nd = "#ff00aa"\n'
    problems = check("plugin/a.py", text)
    assert [p.split(": ", 1)[1].split(",")[0] for p in problems] == [
        "hardcoded URL",
        "hardcoded host name",
        "hardcoded IPv4 address",
        "hardcoded hex colour",
    ]


def test_port_assignments_are_flagged() -> None:
    text = "port = 8080\nserver(listen_port=9000)\nname: int = 3\nother_port: int = 1\n"
    problems = check("plugin/a.py", text)
    assert [p.split(":")[1] for p in problems] == ["1", "2", "4"]


def test_docstrings_tests_and_allowed_files_are_exempt() -> None:
    text = '"""See http://example.org."""\n'
    assert check("plugin/a.py", text) == []
    assert check("tests/a.py", 'a = "http://example.org"\n') == []
    assert check("plugin/allowed.py", 'a = "http://example.org"\n') == []


def test_find_problems_reads_the_config(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.navyk-standards]\nroots = ["plugin", "missing"]\nmax-file-lines = 1\n'
        "max-test-file-lines = 1\nmax-function-lines = 5\nforbidden-comment-words = []\n"
        "literal-roots = []\nliteral-allow = []\n",
        encoding="utf-8",
    )
    (tmp_path / "plugin").mkdir()
    (tmp_path / "plugin" / "a.py").write_text("a = 1\nb = 2\n", encoding="utf-8")
    assert check_standards.find_problems(tmp_path) == ["plugin/a.py: 2 lines, limit 1"]
    assert check_standards.main(tmp_path) == 1


def test_repository_passes_its_own_standards() -> None:
    assert check_standards.main() == 0
