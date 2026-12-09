# SPDX-License-Identifier: MIT
from pathlib import Path

from scripts._walk import repo_root
from scripts.check_keys import DEFAULTS, MESSAGES, find_problems, flatten, main


def _tree(
    tmp_path: Path, code: str, defaults: str = "[a]\nused = 1\n", messages: str = "[m]\nhi = 'x'\n"
) -> Path:
    for rel, text in ((DEFAULTS, defaults), (MESSAGES, messages), ("plugin/navyk/mod.py", code)):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def test_a_consistent_tree_has_no_problems(tmp_path: Path) -> None:
    root = _tree(tmp_path, 'def f(s, c):\n    s.number("a.used")\n    c.msg("m.hi")\n')
    assert find_problems(root) == []
    assert main(root) == 0


def test_an_unused_config_key_and_message_key_are_found(tmp_path: Path) -> None:
    problems = find_problems(_tree(tmp_path, "x = 1\n"))
    assert any("config key a.used" in p for p in problems)
    assert any("message key m.hi" in p for p in problems)
    assert main(tmp_path) == 1


def test_a_key_the_code_uses_but_nobody_defined_is_found(tmp_path: Path) -> None:
    code = (
        'def f(s, c):\n    s.number("a.used")\n    c.msg("m.hi")\n'
        '    s.flag("a.gone")\n    c.msg("m.gone")\n    k = "a.other"\n'
    )
    problems = find_problems(_tree(tmp_path, code))
    assert any("flag('a.gone')" in p for p in problems)
    assert any("msg('m.gone')" in p for p in problems)
    assert any("'a.other'" in p for p in problems)


def test_error_messages_are_used_when_their_code_is_named(tmp_path: Path) -> None:
    messages = "[errors.E_X]\nmessage = 'm'\nhint = 'h'\n"
    code = (
        'def f(s, c):\n    s.number("a.used")\n    c.msg(f"errors.{1}.message")\n    return "E_X"\n'
    )
    assert find_problems(_tree(tmp_path, code, messages=messages)) == []
    assert any(
        "errors.E_X.hint" in p
        for p in find_problems(
            _tree(tmp_path, 'def f(s):\n    s.number("a.used")\n', messages=messages)
        )
    )


def test_file_names_and_docstrings_are_not_keys(tmp_path: Path) -> None:
    code = (
        '"""See a.nothing here."""\ndef f(s, c):\n    s.number("a.used")\n'
        '    c.msg("m.hi")\n    return "a.py", "a.json"\n'
    )
    assert find_problems(_tree(tmp_path, code)) == []


def test_flatten_treats_lists_as_leaves() -> None:
    assert flatten({"a": {"b": [1, 2], "c": "x"}}) == {"a.b", "a.c"}


def test_this_repository_is_consistent() -> None:
    assert find_problems(repo_root()) == []
