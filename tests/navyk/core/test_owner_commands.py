# SPDX-License-Identifier: MIT
"""The owner-only list is defined once and every text that names it reads it from there."""

import argparse
import io

import pytest

from navyk.app import doctor, notice
from navyk.core import owner_commands
from navyk.core.codes import ErrorCode
from navyk.core.result import Failure
from navyk.entry import cli, code_cli
from tests.fakes.world import PROJECT, catalog, make_world

EXPECTED = {
    "approve",
    "reject",
    "rollback",
    "restore",
    "retry",
    "requeue",
    "apply",
    "apply-curator",
    "adopt",
    "unadopt",
    "learn-apply",
}
WHERE = ["session start", "doctor", "navyk code", "E_OWNER_REQUIRED"]


def _words(text: str) -> set[str]:
    return {w.strip(",.`") for w in text.split()}


def _texts() -> dict[str, str]:
    w = make_world()
    w.env.terminal = True
    start = notice.session_start(w.deps, {"source": "startup", "cwd": PROJECT})
    shown = io.StringIO()
    code_cli.run(w.deps, argparse.Namespace(), shown)
    return {
        "session start": str(start["systemMessage"]),
        "doctor": doctor.report(w.deps),
        "navyk code": shown.getvalue(),
        "E_OWNER_REQUIRED": catalog().describe(Failure(ErrorCode.OWNER_REQUIRED)),
    }


def test_the_gate_and_the_texts_share_one_set() -> None:
    assert owner_commands.OWNER_ONLY == EXPECTED
    assert cli._OWNER_ONLY is owner_commands.OWNER_ONLY


@pytest.mark.parametrize("where", WHERE)
def test_every_owner_only_command_is_named_in_the_texts(where: str) -> None:
    text = _texts()[where]
    assert _words(text) >= EXPECTED, EXPECTED - _words(text)


def test_a_command_added_to_the_set_shows_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(owner_commands, "OWNER_ONLY", EXPECTED | {"brand-new"})
    texts = _texts()
    for where in WHERE:
        assert "brand-new" in _words(texts[where]), where


def test_the_hand_written_hint_points_to_adopt() -> None:
    line = catalog().describe(Failure(ErrorCode.SKILL_HAND_WRITTEN, {"name": "deploy"}))
    assert "navyk adopt deploy --code" in line


def test_the_rollback_hint_says_where_to_find_ids() -> None:
    assert "navyk log" in catalog().hint(ErrorCode.ROLLBACK_NOT_FOUND)
