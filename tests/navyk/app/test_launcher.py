# SPDX-License-Identifier: MIT
from navyk.app import launcher
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.scenes import queue_session
from tests.fakes.world import PROJECT, make_world


def _code(result: object) -> ErrorCode:
    assert isinstance(result, Err)
    return result.failure.code


def test_a_review_is_started_detached_with_the_project_in_its_environment() -> None:
    w = make_world()
    row = queue_session(w)
    assert launcher.spawn_review(w.deps, row) == Ok(None)
    [(command, log, detach)] = w.runner.detached
    assert command == ["python3", "-B", "-I", "/plugin/bin/review.py", "run", "s1"]
    assert log == "/state/navyk/logs/s1.log"
    assert detach is True


def test_the_curator_is_started_the_same_way() -> None:
    w = make_world()
    assert launcher.spawn_curate(w.deps, PROJECT) == Ok(None)
    assert w.runner.detached[0][0][4:] == ["curate", PROJECT]


def test_guards_stop_a_start() -> None:
    w = make_world()
    row = queue_session(w)
    w.fs.write_text("/state/navyk/auto-off", "")
    assert _code(launcher.spawn_review(w.deps, row)) is ErrorCode.REVIEW_OFF
    w.fs.files.pop("/state/navyk/auto-off")
    w.env.variables["NAVYK_CHILD"] = "1"
    assert _code(launcher.spawn_review(w.deps, row)) is ErrorCode.REVIEW_CHILD
    w.env.variables.clear()
    w.fs.write_text("/state/navyk/review.lock", "x")
    assert _code(launcher.spawn_review(w.deps, row)) is ErrorCode.REVIEW_BUSY
    w.fs.files.pop("/state/navyk/review.lock")
    w.reviewer.present = False
    assert _code(launcher.spawn_review(w.deps, row)) is ErrorCode.REVIEW_NO_CLAUDE
    assert w.runner.detached == []


def test_review_can_be_switched_off() -> None:
    w = make_world("[review]\nenabled = false\n")
    assert _code(launcher.spawn_review(w.deps, queue_session(w))) is ErrorCode.REVIEW_OFF


def test_next_takes_the_oldest_pending_session() -> None:
    w = make_world()
    assert _code(launcher.spawn_next(w.deps)) is ErrorCode.QUEUE_EMPTY
    queue_session(w, session="s1")
    assert launcher.spawn_next(w.deps) == Ok(None)
