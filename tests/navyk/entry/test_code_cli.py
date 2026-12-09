# SPDX-License-Identifier: MIT
"""`navyk code`: a fresh owner code, only for a person at a terminal."""

import argparse
import io
from pathlib import Path

import pytest

from navyk.app import owner
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok, Result
from navyk.entry import cli, code_cli
from tests.fakes.real import Install, install
from tests.fakes.world import PLUGIN, make_world

ROOT = str(PLUGIN)


def _run(*, terminal: bool, toml: str | None = None) -> tuple[Result[None], str, int]:
    w = make_world(toml)
    w.env.terminal = terminal
    out = io.StringIO()
    done = code_cli.run(w.deps, argparse.Namespace(), out)
    return done, out.getvalue(), owner.valid_count(w.deps)


def test_without_a_terminal_it_refuses_and_stores_nothing() -> None:
    done, text, stored = _run(terminal=False)
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.CODE_NO_TERMINAL
    assert text == ""
    assert stored == 0


def test_at_a_terminal_it_prints_a_code_that_the_gate_accepts() -> None:
    w = make_world()
    w.env.terminal = True
    out = io.StringIO()
    assert isinstance(code_cli.run(w.deps, argparse.Namespace(), out), Ok)
    code = out.getvalue().split("owner code ")[1].split()[0]
    assert isinstance(owner.require(w.deps, code), Ok)
    assert "60 minutes" in out.getvalue()


def test_every_call_adds_a_code_up_to_the_cap() -> None:
    w = make_world("[approval]\ncodes_max = 2\n")
    w.env.terminal = True
    for _ in range(3):
        code_cli.run(w.deps, argparse.Namespace(), io.StringIO())
    assert owner.valid_count(w.deps) == 2


def test_with_the_proof_off_it_says_so_and_prints_no_code() -> None:
    done, text, stored = _run(terminal=True, toml="[approval]\nrequire_owner = false\n")
    assert isinstance(done, Ok)
    assert "switched off" in text
    assert stored == 0


@pytest.fixture
def inst(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Install:
    return install(tmp_path, monkeypatch)


@pytest.mark.usefixtures("inst")
def test_the_command_line_refuses_without_a_tty_and_works_with_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    refused = io.StringIO()
    assert cli.main(ROOT, ["code"], refused) == 1
    assert "E_CODE_NO_TERMINAL" in refused.getvalue()
    assert "navyk code" in refused.getvalue()
    monkeypatch.setattr("navyk.adapters.env.ProcessEnvironment.is_terminal", lambda _self: True)
    shown = io.StringIO()
    assert cli.main(ROOT, ["code"], shown) == 0
    code = shown.getvalue().split("owner code ")[1].split()[0]
    answer = io.StringIO()
    cli.main(ROOT, ["reject", "ab12cd34", "--code", code], answer)
    assert "E_OWNER_REQUIRED" not in answer.getvalue()
