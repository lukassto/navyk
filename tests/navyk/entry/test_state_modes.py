# SPDX-License-Identifier: MIT
"""Every file and folder navyk creates on a real disk has the mode it should, under umask 022."""

import io
import json
import os
import stat
from collections.abc import Iterator
from pathlib import Path

import pytest

from navyk.entry import cli, hooks
from tests.fakes.real import Install, install
from tests.fakes.world import PLUGIN

ROOT = str(PLUGIN)


@pytest.fixture
def inst(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Install]:
    old = os.umask(0o022)  # the common default: a hidden chmod of 0o666 would show as 0o644
    try:
        yield install(tmp_path, monkeypatch)
    finally:
        os.umask(old)


def _run(*argv: str) -> str:
    out = io.StringIO()
    cli.main(ROOT, list(argv), out)
    return out.getvalue()


def _modes(root: Path) -> tuple[dict[str, int], dict[str, int]]:
    files: dict[str, int] = {}
    folders: dict[str, int] = {}
    for path in sorted(root.rglob("*")):
        mode = stat.S_IMODE(path.lstat().st_mode)
        (folders if path.is_dir() else files)[str(path.relative_to(root))] = mode
    return files, folders


def test_a_full_review_stage_approve_flow_creates_private_state(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    (inst.home / "config.toml").unlink()
    _run("setup")
    (inst.home / "config.toml").write_text(
        f'[review]\nclaude_command = "{inst.claude}"\ndetach = false\nmin_tool_calls = 3\n'
        '[policy]\napproval = "on"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr("sys.stdin", io.StringIO(inst.payload()))
    monkeypatch.setattr("sys.stdout", io.StringIO())
    assert hooks.session_end(ROOT) == 0
    start = io.StringIO()
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"cwd": str(inst.project)})))
    monkeypatch.setattr("sys.stdout", start)
    assert hooks.session_start(ROOT) == 0
    item = _run("staged").split()[0]
    code = str(json.loads(start.getvalue())["systemMessage"]).split("owner code ")[1].split()[0]
    assert "Applied" in _run("approve", item, "--code", code)

    files, folders = _modes(inst.home)
    files = {n: m for n, m in files.items() if not n.startswith("projects/")}  # Claude's own
    folders = {n: m for n, m in folders.items() if not n.startswith("projects")}
    assert {"config.toml", "owner-codes.json", "ledger.jsonl", "reviewed.jsonl"} <= set(files)
    assert any(name.startswith("staged/") for name in files)
    assert any(name.startswith("snapshots/") for name in files)
    assert {name: mode for name, mode in files.items() if mode != 0o600} == {}
    assert {name: mode for name, mode in folders.items() if mode != 0o700} == {}
    assert files["config.toml"] == 0o600


def test_skills_navyk_writes_into_the_project_stay_normal_files(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = inst.skill()
    skill.chmod(0o666)  # an existing file that others can write is never kept that way
    monkeypatch.setattr("sys.stdin", io.StringIO(inst.payload()))
    monkeypatch.setattr("sys.stdout", io.StringIO())
    (inst.home / "config.toml").write_text(
        f'[review]\nclaude_command = "{inst.claude}"\ndetach = false\nmin_tool_calls = 3\n',
        encoding="utf-8",
    )
    assert hooks.session_end(ROOT) == 0
    assert "with uv" in skill.read_text(encoding="utf-8")
    mode = stat.S_IMODE(skill.stat().st_mode)
    assert mode & 0o002 == 0
    assert mode & 0o600 == 0o600
    created = inst.project / ".claude" / "skills"
    assert stat.S_IMODE(created.stat().st_mode) & 0o022 == 0


def test_setup_tightens_state_that_others_could_write_and_says_so(inst: Install) -> None:
    owner_codes = inst.home / "owner-codes.json"
    owner_codes.write_text("{}", encoding="utf-8")
    owner_codes.chmod(0o666)
    (inst.home / "queue.jsonl").write_text("", encoding="utf-8")
    inst.home.chmod(0o777)
    assert "chmod -R go-rwx" in _run("doctor")
    assert str(owner_codes) in _run("doctor")
    assert "private to you" in _run("setup")
    assert stat.S_IMODE(owner_codes.stat().st_mode) == 0o600
    assert stat.S_IMODE(inst.home.stat().st_mode) == 0o700
    assert "chmod -R go-rwx" not in _run("doctor")
