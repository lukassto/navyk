# SPDX-License-Identifier: MIT
"""A hook never breaks the session. A failure leaves one line: code and exception type."""

import io
import json
from pathlib import Path
from typing import Any

import pytest

from navyk.app.deps import Deps
from navyk.entry import hooks
from navyk.entry.hook_runner import Handler, run_hook
from tests.fakes.real import Install, install
from tests.fakes.world import PLUGIN

ROOT = str(PLUGIN)
LEAK = "text from a session, never to be logged"


class Boom(Exception):  # noqa: N818 - a stand-in for any bug
    pass


def _explode(_deps: Deps, _payload: dict[str, Any]) -> str | None:
    raise Boom(LEAK)


def _say(_deps: Deps, _payload: dict[str, Any]) -> str | None:
    return "hello"


def _run(handler: Handler, stdin: str = "{}") -> tuple[int, str]:
    out = io.StringIO()
    return run_hook(handler, ROOT, io.StringIO(stdin), out), out.getvalue()


@pytest.fixture
def inst(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Install:
    return install(tmp_path, monkeypatch)


def test_a_failing_handler_exits_zero_and_logs_one_line(inst: Install) -> None:
    assert _run(_explode) == (0, "")
    lines = (inst.home / "logs" / "hooks.log").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert "E_HOOK_FAILED" in lines[0]
    assert "hook=explode" in lines[0]
    assert "exception=Boom" in lines[0]
    assert LEAK not in lines[0]


def test_failures_add_lines_and_a_good_run_adds_none(inst: Install) -> None:
    _run(_explode)
    assert _run(_say) == (0, "hello\n")
    _run(_explode)
    log = inst.home / "logs" / "hooks.log"
    assert len(log.read_text(encoding="utf-8").splitlines()) == 2


def test_bad_input_is_logged_and_still_exits_zero(inst: Install) -> None:
    assert _run(_say, "{not json")[0] == 0
    assert "exception=JSONDecodeError" in (inst.home / "logs" / "hooks.log").read_text("utf-8")


def test_an_unwritable_log_still_exits_zero(inst: Install) -> None:
    (inst.home / "logs").write_text("a file where the folder should be", encoding="utf-8")
    assert _run(_explode) == (0, "")


def test_a_broken_config_exits_zero(inst: Install) -> None:
    (inst.home / "config.toml").write_text("[review]\nbogus = 1\n", encoding="utf-8")
    assert _run(_say) == (0, "")
    assert not (inst.home / "logs").exists()


@pytest.mark.usefixtures("inst")
def test_a_failing_logger_cannot_change_the_exit_status(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object, **_kwargs: object) -> str:
        raise RuntimeError

    monkeypatch.setattr("navyk.core.messages.Catalog.msg", broken)
    assert _run(_explode)[0] == 0


def _invalid_config(inst: Install) -> None:
    (inst.home / "config.toml").write_text("[review]\nbogus = 1\n", encoding="utf-8")


def _start(monkeypatch: pytest.MonkeyPatch, source: str) -> tuple[int, str]:
    out = io.StringIO()
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"source": source})))
    monkeypatch.setattr("sys.stdout", out)
    return hooks.session_start(ROOT), out.getvalue()


def test_an_invalid_config_is_announced_to_the_owner_at_a_session_start(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    _invalid_config(inst)
    code, text = _start(monkeypatch, "startup")
    assert code == 0
    answer = json.loads(text)
    assert list(answer) == ["systemMessage"]  # nothing for the model's context
    assert "review.bogus" in answer["systemMessage"]
    assert "navyk doctor" in answer["systemMessage"]
    assert "Traceback" not in text
    assert not (inst.home / "logs" / "hooks.log").exists()


def test_the_other_hooks_and_a_compaction_stay_quiet_with_an_invalid_config(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    _invalid_config(inst)
    assert _start(monkeypatch, "compact") == (0, "")
    assert _run(_say) == (0, "")
    assert _run(_say, "{not json") == (0, "")


@pytest.mark.usefixtures("inst")
def test_a_valid_config_gets_no_config_notice(monkeypatch: pytest.MonkeyPatch) -> None:
    _, text = _start(monkeypatch, "startup")
    assert "configuration is not valid" not in text
