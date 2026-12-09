# SPDX-License-Identifier: MIT
"""The version guard of the entry scripts, tested on a real old and a real floor interpreter."""

import ast
import importlib.util
import os
import shutil
import subprocess
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

from navyk.app.config import PYTHON_FLOOR
from navyk.core.pyversion import parse_floor, show
from navyk.core.result import Ok
from tests.fakes.real import install
from tests.fakes.world import PLUGIN, catalog

BIN = PLUGIN / "bin"
ROOT = PLUGIN.parent
OLD_PYTHON = "/usr/bin/python3"  # macOS ships 3.9 here
SCRIPTS = ("session_start.py", "session_end.py", "checkpoint.py", "review.py", "navyk_cli.py")
FAILING_SCRIPTS = ("review.py", "navyk_cli.py")  # the others are hooks and must exit 0
OLD_SYNTAX = (3, 7)  # the lowest feature version `ast.parse` accepts


def _guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("navyk_test_guard", BIN / "_guard.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _floor() -> tuple[int, int]:
    parsed = parse_floor((PLUGIN / PYTHON_FLOOR).read_text(encoding="utf-8"))
    assert isinstance(parsed, Ok)
    return parsed.value


def _run(command: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed interpreters and repository scripts
        command, capture_output=True, text=True, env=env, timeout=120, check=False
    )


def test_the_guard_message_is_the_one_in_the_catalog() -> None:
    text = catalog().msg("doctor.python_old", floor="3.12", found="3.9")
    assert _guard().MESSAGE.format(floor="3.12", found="3.9") == text


def test_one_floor_file_feeds_the_guard_the_toolchain_and_the_docs() -> None:
    floor = _floor()
    assert _guard().read_floor() == floor
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["requires-python"] == f">={show(floor)}"
    assert pyproject["tool"]["ruff"]["target-version"] == f"py{floor[0]}{floor[1]}"
    assert pyproject["tool"]["mypy"]["python_version"] == show(floor)
    install_guide = (ROOT / "docs/how-to/install.md").read_text(encoding="utf-8")
    assert f"Python {show(floor)}" in install_guide


def test_the_guard_parses_as_old_python_without_modern_syntax() -> None:
    source = (BIN / "_guard.py").read_text(encoding="utf-8")
    tree = ast.parse(source, feature_version=OLD_SYNTAX)
    modern = (ast.JoinedStr, ast.NamedExpr, ast.AnnAssign, ast.Match, ast.TypeAlias)
    assert [n for n in ast.walk(tree) if isinstance(n, modern)] == []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            assert node.returns is None
            assert all(a.annotation is None for a in node.args.args)


def test_the_guard_lets_a_current_interpreter_through_and_survives_a_missing_floor(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    guard = _guard()
    guard.require()
    monkeypatch.setattr(guard, "FLOOR_FILE", str(tmp_path / "missing.txt"))
    guard.require()
    guard.require((99, 0, 0))
    assert capsys.readouterr().err == ""


def test_the_guard_ends_quietly_below_the_floor(capsys: pytest.CaptureFixture[str]) -> None:
    guard = _guard()
    with pytest.raises(SystemExit) as stop:
        guard.require((3, 9, 6))
    assert stop.value.code == 0
    assert capsys.readouterr().err == (
        "navyk needs Python 3.12 or newer (found 3.9). "
        "Install it and make python3 point to it, see the install guide.\n"
    )


def test_the_guard_can_end_with_a_failure_status() -> None:
    with pytest.raises(SystemExit) as stop:
        _guard().require((3, 9, 6), status=1)
    assert stop.value.code == 1


@pytest.mark.parametrize(("script", "status"), [("navyk_cli.py", 1), ("review.py", 1)])
def test_the_command_line_and_the_review_ask_the_guard_for_a_failure_status(
    script: str, status: int
) -> None:
    source = (BIN / script).read_text(encoding="utf-8")
    assert f"_guard.require(status={status})" in source


def _old_interpreter_version() -> tuple[int, int] | None:
    if not Path(OLD_PYTHON).exists():
        return None
    done = _run([OLD_PYTHON, "-c", "import sys; print(*sys.version_info[:2])"])
    if done.returncode != 0:
        return None
    major, minor = done.stdout.split()
    return int(major), int(minor)


@pytest.mark.parametrize("script", SCRIPTS)
def test_an_old_system_python_gets_one_plain_line_and_the_scripts_status(script: str) -> None:
    found = _old_interpreter_version()
    if found is None or found >= _floor():
        pytest.skip(f"{OLD_PYTHON} is missing or not older than the floor")
    done = _run([OLD_PYTHON, "-I", str(BIN / script)])
    assert done.returncode == (1 if script in FAILING_SCRIPTS else 0)
    assert done.stdout == ""
    assert done.stderr == (
        f"navyk needs Python {show(_floor())} or newer (found {show(found)}). "
        "Install it and make python3 point to it, see the install guide.\n"
    )


def test_the_plugin_runs_on_the_floor_interpreter(tmp_path: Path) -> None:
    uv = shutil.which("uv")
    floor = show(_floor())
    if uv is None or _run([uv, "python", "find", floor]).returncode != 0:
        pytest.skip(f"uv or Python {floor} is not available")
    inst = install(tmp_path)
    env = {**os.environ, **inst.env(), "PATH": os.environ["PATH"]}
    done = _run(
        [
            uv,
            "run",
            "--no-project",
            "--python",
            floor,
            "python",
            "-I",
            str(BIN / "navyk_cli.py"),
            "doctor",
        ],
        env,
    )
    assert done.returncode == 0, done.stderr
    assert f"python: {floor} (needs {floor} or newer)" in done.stdout
