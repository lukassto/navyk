# SPDX-License-Identifier: MIT
"""A reviewer failure from a limit or a denial is not a content failure."""

from navyk.app import queueing
from navyk.app.review import run_review
from navyk.core.codes import ErrorCode
from navyk.core.failure import DENIED, LIMIT, classify
from navyk.core.result import Err, Ok
from tests.fakes.scenes import queue_session
from tests.fakes.world import World, make_world

LIMITS = ("usage limit reached", r"\b429\b")
DENIALS = ("has been denied",)


def _fail_with(w: World, text: str, code: int = 1) -> None:
    w.reviewer.stdout = text
    w.reviewer.returncode = code


def test_classify_reads_the_patterns_from_the_output() -> None:
    assert classify("Claude AI usage limit reached|170", LIMITS, DENIALS) == LIMIT
    assert classify("API Error: 429 rate", LIMITS, DENIALS) == LIMIT
    assert classify("Write has been denied", LIMITS, DENIALS) == DENIED
    assert classify("segfault", LIMITS, DENIALS) == ""
    assert classify("x", ("(",), ()) == ""  # a broken pattern is ignored, not fatal


def test_a_usage_limit_does_not_use_up_an_attempt_and_backs_off() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "Claude AI usage limit reached")
    done = run_review(w.deps, "s1")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.REVIEW_LIMIT
    row = queueing.find(w.deps, "s1")
    assert row is not None
    assert (row.attempts, row.deferred, row.defer_reason) == (0, 1, "limit")
    assert queueing.next_pending(w.deps) is None  # backing off
    w.clock.advance(minutes=61)
    assert queueing.next_pending(w.deps) is not None


def test_a_denial_is_deferred_too_and_a_content_failure_still_counts() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "Write has been denied")
    done = run_review(w.deps, "s1")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.REVIEW_DENIED
    _fail_with(w, "boom")
    second = run_review(w.deps, "s1")
    assert isinstance(second, Err)
    assert second.failure.code is ErrorCode.REVIEW_FAILED
    row = queueing.find(w.deps, "s1")
    assert row is not None
    assert (row.attempts, row.deferred) == (1, 1)


def test_a_denial_with_a_clean_exit_and_no_drafts_is_deferred() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "Write has been denied", code=0)
    done = run_review(w.deps, "s1")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.REVIEW_DENIED


def test_the_total_cap_ends_the_chain() -> None:
    w = make_world("[review]\nmax_deferrals = 2\ndeferral_minutes = 1\n")
    queue_session(w)
    _fail_with(w, "usage limit reached")
    for _ in range(2):
        run_review(w.deps, "s1")
        w.clock.advance(minutes=2)
    assert queueing.next_pending(w.deps) is None
    stuck = queueing.stuck(w.deps)
    assert stuck == {"limit": 1}


def test_a_successful_run_after_a_deferral_clears_the_row() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "usage limit reached")
    run_review(w.deps, "s1")
    w.clock.advance(minutes=61)
    _fail_with(w, "", code=0)
    assert isinstance(run_review(w.deps, "s1"), Ok)
    assert queueing.find(w.deps, "s1") is None
