# SPDX-License-Identifier: MIT
"""`navyk explain` through the real entry point, with a real temporary installation."""

import io
import json
from pathlib import Path

import pytest

from navyk.entry import cli
from tests.fakes.real import install
from tests.fakes.world import PLUGIN

ROOT = str(PLUGIN)


def _run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    return cli.main(ROOT, list(argv), out), out.getvalue()


def test_explain_by_id_by_path_and_as_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inst = install(tmp_path, monkeypatch)
    code, text = _run("explain", "s1")
    assert code == 0
    assert "Session s1" in text
    assert "verdict: enough material" in text
    assert "always use uv" not in text
    assert _run("explain", str(inst.transcript))[1] == text
    code, body = _run("explain", "s1", "--json")
    assert code == 0
    assert json.loads(body)["window"]["tool_calls"] == 5


def test_explain_refuses_a_path_outside_the_projects_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install(tmp_path, monkeypatch)
    stray = tmp_path / "stray.jsonl"
    stray.write_text("{}\n", encoding="utf-8")
    code, text = _run("explain", str(stray))
    assert code == 1
    assert text.startswith("E_EXPLAIN_OUTSIDE")
    assert _run("explain", "nope")[1].startswith("E_EXPLAIN_NOT_FOUND")
