# SPDX-License-Identifier: MIT
import json
import re
import tomllib
from pathlib import Path

from scripts._walk import repo_root
from scripts.gen_reference import (
    DEFAULTS,
    HOOKS,
    MESSAGES,
    PAGES,
    config_entries,
    main,
    render_config,
    render_errors,
    render_hooks,
)

CONFIG = (
    "# the intro\n\n[a]\n# first line\n# second line\nkey = 1\n\n"
    '# only a note\nlist = [\n  "x",\n]\nlong = ["' + "y" * 80 + '"]\n'
)


def _tree(tmp_path: Path) -> Path:
    files = {
        DEFAULTS: CONFIG,
        MESSAGES: "[errors.E_ONE]\nmessage = 'one | pipe'\nhint = 'fix it'\n",
        HOOKS: json.dumps(
            {
                "hooks": {
                    "Stop": [{"hooks": [{"command": "run", "timeout": 5}]}],
                    "SessionStart": [
                        {"matcher": "a|b", "hooks": [{"command": "go", "timeout": 7}]}
                    ],
                }
            }
        ),
    }
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def test_the_comment_above_a_key_is_its_meaning() -> None:
    entries = config_entries(CONFIG)
    assert entries[0] == ("a.key", "`1`", "first line second line")
    assert entries[1] == ("a.list", '`["x"]`', "only a note")
    assert entries[2][1] == "1 items, see defaults.toml"


def test_the_pages_render() -> None:
    assert "| `a.key` | `1` | first line second line |" in render_config(CONFIG)
    errors = render_errors("[errors.E_ONE]\nmessage = 'one | pipe'\nhint = 'fix'\n")
    assert "| `E_ONE` | one \\| pipe | fix |" in errors
    hooks = render_hooks(
        json.dumps({"hooks": {"Stop": [{"hooks": [{"command": "run", "timeout": 5}]}]}})
    )
    assert "| Stop | all | `run` | 5 s |" in hooks


def test_write_then_check_then_drift(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    assert main(root, ["--check"]) == 1
    assert main(root, []) == 0
    assert all((root / rel).is_file() for rel in PAGES.values())
    assert main(root, ["--check"]) == 0
    (root / PAGES["config"]).write_text("edited", encoding="utf-8")
    assert main(root, ["--check"]) == 1


def test_the_repository_pages_are_current() -> None:
    assert main(repo_root(), ["--check"]) == 0


def test_a_key_with_a_digit_keeps_its_own_comment() -> None:
    entries = config_entries("[r]\n# about fts\nfts5 = true\n# about limit\ndefault_limit = 5\n")
    assert [e[0] for e in config_entries("[r]\n# shared\na = 1\nb = 2\n\nc = 3\n")] == [
        "r.a",
        "r.b",
        "r.c",
    ]
    assert entries[0] == ("r.fts5", "`true`", "about fts")
    assert entries[1] == ("r.default_limit", "`5`", "about limit")


def _flatten(table: dict[str, object], prefix: str = "") -> list[str]:
    keys: list[str] = []
    for name, value in table.items():
        if isinstance(value, dict):
            keys += _flatten(value, f"{prefix}{name}.")
        else:
            keys.append(f"{prefix}{name}")
    return keys


def test_every_config_key_is_in_the_page_with_its_own_comment() -> None:
    root = repo_root()
    text = (root / DEFAULTS).read_text(encoding="utf-8")
    page = (root / PAGES["config"]).read_text(encoding="utf-8")
    keys = _flatten(tomllib.loads(text))
    assert [key for key, _, _ in config_entries(text)] == keys
    for key in keys:
        assert f"| `{key}` |" in page, key
    for key, _, meaning in config_entries(text):
        assert meaning, key  # every key is described, alone or as part of a group
        assert meaning == _comment_above(text, key), key
        assert any(
            line.startswith(f"| `{key}` |") and line.endswith(f"| {meaning} |")
            for line in page.splitlines()
        ), key


def _comment_above(text: str, dotted: str) -> str:
    """The nearest comment block above the key's line, found independently of the generator."""
    section, name = dotted.rsplit(".", 1)
    lines = text.splitlines()
    start = lines.index(f"[{section}]")
    at = next(i for i in range(start, len(lines)) if lines[i].startswith(f"{name} ="))
    block: list[str] = []
    for line in reversed(lines[start:at]):
        if line.startswith("#"):
            block.insert(0, line.lstrip("# ").rstrip())
        elif block or not re.match(r"^[a-z0-9_]+ =", line):
            break
    return " ".join(block)
