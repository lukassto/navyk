# SPDX-License-Identifier: MIT
"""The pass lock: exclusive create, exclusive takeover, owner-only release, renewal."""

import pytest

from navyk.app import lock, problems
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from navyk.core.settings import merge_settings
from tests.fakes.world import PLUGIN, make_world

LOCK = "/state/navyk/review.lock"


def _code(result: object) -> ErrorCode:
    assert isinstance(result, Err)
    return result.failure.code


def _token(result: object) -> str:
    assert isinstance(result, Ok)
    return str(result.value)


def test_a_stale_lock_is_ignored_and_a_fresh_one_is_not() -> None:
    w = make_world()
    first = _token(lock.acquire(w.deps, "review s1"))
    assert lock.held(w.deps)
    assert _code(lock.acquire(w.deps, "review s2")) is ErrorCode.REVIEW_BUSY
    w.clock.advance(hours=2, minutes=1)
    assert not lock.held(w.deps)
    second = _token(lock.acquire(w.deps, "review s2"))
    lock.release(w.deps, first)  # the old owner must not remove the new owner's lock
    assert lock.held(w.deps)
    lock.release(w.deps, second)
    assert not lock.held(w.deps)


def test_two_competing_acquirers_have_one_winner() -> None:
    w = make_world()
    results = [lock.acquire(w.deps, f"review s{n}") for n in (1, 2)]
    assert isinstance(results[0], Ok)
    assert _code(results[1]) is ErrorCode.REVIEW_BUSY
    assert w.fs.files[LOCK].startswith("review s1 ")


def test_the_check_and_the_create_are_one_step() -> None:
    # The second start sees no lock when it checks, because the first one is created in between.
    # Only the exclusive create decides, so the second start still loses.
    w = make_world()
    real = w.fs.create_exclusive
    calls: list[str] = []

    def racing(path: str, text: str, mode: int = 0o644) -> bool:
        calls.append(text)
        if len(calls) == 1:
            real(path, "review s1 racing\n", mode)
        return real(path, text, mode)

    w.fs.create_exclusive = racing  # type: ignore[method-assign]  # a racing double of the fake
    assert _code(lock.acquire(w.deps, "review s2")) is ErrorCode.REVIEW_BUSY
    assert w.fs.files[LOCK] == "review s1 racing\n"


def test_a_stale_lock_is_taken_over_once() -> None:
    w = make_world()
    lock.acquire(w.deps, "review s1")
    w.clock.advance(hours=3)
    assert isinstance(lock.acquire(w.deps, "review s2"), Ok)
    assert w.fs.files[LOCK].startswith("review s2 ")
    assert _code(lock.acquire(w.deps, "review s3")) is ErrorCode.REVIEW_BUSY
    assert [n for n in w.fs.files if ".stale-" in n] == []


def test_a_lock_that_cannot_be_written_is_an_io_error() -> None:
    w = make_world()
    w.fs.broken.add("review.lock")
    assert _code(lock.acquire(w.deps, "review s1")) is ErrorCode.IO_WRITE


def test_a_start_that_saw_the_stale_lock_cannot_remove_the_fresh_one_of_the_winner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Both starts saw the same stale lock. The winner already replaced it by a fresh lock when
    # the slower start moves the file aside: it must notice, put the fresh lock back and give up.
    w = make_world()
    lock.acquire(w.deps, "review s1")
    w.clock.advance(hours=3)
    winner = _token(lock.acquire(w.deps, "review s2"))
    monkeypatch.setattr(lock, "held", lambda _deps: False)  # the slow start's old look at the file
    assert _code(lock.acquire(w.deps, "review s3")) is ErrorCode.REVIEW_BUSY
    assert w.fs.files[LOCK] == winner
    assert [n for n in w.fs.files if ".stale-" in n] == []


def test_a_takeover_that_loses_the_move_is_busy() -> None:
    w = make_world()
    lock.acquire(w.deps, "review s1")
    w.clock.advance(hours=3)
    real = w.fs.move

    def second_start_won(source: str, target: str, mode: int = 0o755) -> None:
        real(source, target, mode)
        real(target, source, mode)  # another start moved it aside and back
        w.fs.files.pop(source)  # and removed it before our move ran
        real(source, target, mode)  # raises: nothing left to move

    w.fs.move = second_start_won  # type: ignore[method-assign,assignment]  # a racing double of the fake
    assert _code(lock.acquire(w.deps, "review s2")) is ErrorCode.REVIEW_BUSY


def test_a_refresh_renews_the_age_only_for_the_owner() -> None:
    w = make_world()
    mine = _token(lock.acquire(w.deps, "review s1"))
    w.clock.advance(hours=1, minutes=50)
    lock.refresh(w.deps, mine)
    w.clock.advance(minutes=20)  # 2h10 after the start, 20 minutes after the refresh
    assert lock.held(w.deps)
    lock.refresh(w.deps, "review other 2026\n")
    w.clock.advance(hours=2)
    assert not lock.held(w.deps)


def test_a_release_with_the_wrong_token_keeps_the_lock() -> None:
    w = make_world()
    _token(lock.acquire(w.deps, "review s1"))
    lock.release(w.deps, "review s2 2026\n")
    assert lock.held(w.deps)


@pytest.mark.parametrize("stale", [3600, 1800])
def test_a_stale_limit_that_a_running_step_can_exceed_is_refused(stale: int) -> None:
    defaults = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")
    refused = merge_settings(defaults, f"[review]\nlock_stale_seconds = {stale}\n")
    assert isinstance(refused, Err)
    assert refused.failure.code is ErrorCode.CONFIG_INVALID
    assert "lock_stale_seconds" in str(refused.failure.params["detail"])


def test_a_stale_limit_above_both_timeouts_is_accepted() -> None:
    defaults = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")
    assert isinstance(merge_settings(defaults, "[review]\nlock_stale_seconds = 3601\n"), Ok)


def test_an_empty_lock_left_by_a_killed_pass_is_taken_over_after_a_short_wait() -> None:
    w = make_world()
    w.fs.write_text(LOCK, "", 0o600)  # a pass killed between creating the file and writing to it
    assert lock.held(w.deps)  # a writer between create and write is respected
    assert _code(lock.acquire(w.deps, "review s1")) is ErrorCode.REVIEW_BUSY
    w.clock.advance(seconds=119)
    assert lock.held(w.deps)
    w.clock.advance(seconds=2)
    assert not lock.held(w.deps)
    taken = _token(lock.acquire(w.deps, "review s1"))
    assert w.fs.files[LOCK] == taken
    assert [str(p.code) for p in problems.recent(w.deps)] == ["E_REVIEW_LOCK_STALE"]


def test_an_unreadable_lock_counts_as_empty() -> None:
    w = make_world()
    w.fs.write_text(LOCK, "review s9 2026\n", 0o600)
    w.clock.advance(minutes=5)
    w.fs.broken.add("review.lock")  # reads fail, so there is no owner to wait for
    assert not lock.held(w.deps)


def test_a_lock_with_an_owner_still_waits_for_the_long_limit() -> None:
    w = make_world()
    _token(lock.acquire(w.deps, "review s1"))
    w.clock.advance(minutes=30)
    assert lock.held(w.deps)  # the short limit is for empty files only
