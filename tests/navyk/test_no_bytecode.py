# SPDX-License-Identifier: MIT
"""The installed plugin folder must equal the release tag: nothing may write bytecode into it.

Claude Code installs the plugin into its cache and runs the scripts from there. A `__pycache__`
folder next to them would make the installed copy differ from the tag.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.fakes.world import PLUGIN

SCRIPTS = [
    ("session_start.py", "{}"),
    ("session_end.py", "{}"),
    ("checkpoint.py", "{}"),
    ("prompt_submit.py", "{}"),
    ("review.py", ""),
    ("navyk_cli.py", ""),
]


def _leftovers(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.name == "__pycache__" or p.suffix == ".pyc")


@pytest.mark.parametrize(("script", "stdin"), SCRIPTS)
def test_an_entry_script_leaves_no_bytecode_in_the_plugin_folder(
    tmp_path: Path, script: str, stdin: str
) -> None:
    copy = tmp_path / "plugin"
    shutil.copytree(PLUGIN, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    args = ["doctor"] if script == "navyk_cli.py" else []
    # Without -B on the command line and without PYTHONDONTWRITEBYTECODE in the environment, so
    # the script itself has to stop the interpreter.
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "NAVYK_HOME": str(tmp_path / "state")}
    subprocess.run(  # noqa: S603 - fixed interpreter and repository scripts
        [sys.executable, "-I", str(copy / "bin" / script), *args],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(tmp_path),
        timeout=60,
        check=False,
    )
    assert _leftovers(copy) == []


def test_every_hook_command_turns_bytecode_off() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    commands = [h["command"] for group in hooks.values() for g in group for h in g["hooks"]]
    assert commands
    assert all(c.startswith("python3 -B -I ") for c in commands)
