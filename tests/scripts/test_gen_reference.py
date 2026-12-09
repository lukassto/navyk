# SPDX-License-Identifier: MIT
import json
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
