# SPDX-License-Identifier: MIT
"""A reviewer failure gets a reason, a back-off, and a missing login waits for the owner."""

from navyk.app import doctor, notice, problems, queueing
from navyk.app.review import run_review
from navyk.core.codes import ErrorCode
from navyk.core.failure import AUTH, CRASHED, EMPTY, ERROR, TIMEOUT, classify, reason_of
from navyk.core.result import Err, Ok
from navyk.ports.process import TIMED_OUT
from tests.fakes.scenes import queue_session
from tests.fakes.world import World, make_world


def _fail_with(w: World, text: str, code: int = 1) -> None:
    w.reviewer.stdout = text
    w.reviewer.stderr = ""
    w.reviewer.returncode = code


def test_the_default_patterns_know_a_missing_login() -> None:
    s = make_world().deps.settings
    for text in (
        "Not logged in",
        "Not logged in - Please run /login",
        "Authentication failed, please try again",
        "Invalid API key",
        "OAuth token has expired",
    ):
        assert classify(text, (), (), s.words("review.auth_patterns")) == AUTH, text
    assert classify("segfault", (), (), s.words("review.auth_patterns")) == ""


def test_the_reason_of_other_failures_is_short_and_plain() -> None:
    assert reason_of(TIMED_OUT, "timed out", TIMED_OUT) == TIMEOUT
    assert reason_of(139, "", TIMED_OUT) == CRASHED
    assert reason_of(-9, "", TIMED_OUT) == CRASHED
    assert reason_of(1, "  \n", TIMED_OUT) == EMPTY
    assert reason_of(1, "boom", TIMED_OUT) == ERROR


def test_a_missing_login_waits_for_the_owner_and_costs_no_attempt() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "Not logged in")
    done = run_review(w.deps, "s1")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.REVIEW_AUTH
    row = queueing.find(w.deps, "s1")
    assert row is not None
    assert (row.attempts, row.deferred, row.defer_reason) == (0, 1, "auth")
    assert row.retry_after > w.deps.now_iso()
    assert queueing.next_pending(w.deps) is None
    assert [p.code for p in problems.rows(w.deps)] == ["E_REVIEW_AUTH"]
    assert "`claude` and log in" in doctor.report(w.deps)
    assert "`claude` and log in" in notice.build_notice(w.deps, row.project)


def test_the_login_words_in_an_honest_clean_review_are_not_a_failure() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "This session fixed the login page. Nothing to learn. Not logged in users...", 0)
    assert isinstance(run_review(w.deps, "s1"), Ok)
    assert w.queue.reviewed()[0]["note"] == "no proposals"


def test_a_missing_login_is_capped_like_every_deferral() -> None:
    w = make_world("[review]\nmax_deferrals = 2\ndeferral_minutes = 1\n")
    queue_session(w)
    _fail_with(w, "Not logged in")
    for _ in range(2):
        run_review(w.deps, "s1")
        w.clock.advance(minutes=2)
    assert queueing.next_pending(w.deps) is None
    assert queueing.stuck(w.deps) == {"auth": 1}


def test_another_failure_backs_off_and_names_its_reason() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "boom")
    done = run_review(w.deps, "s1")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.REVIEW_FAILED
    assert done.failure.params["reason"] == "it reported an error"
    [problem] = problems.rows(w.deps)
    assert "it reported an error" in problem.message
    assert problem.subject == "error"
    assert queueing.next_pending(w.deps) is None  # not retried within the same second
    w.clock.advance(minutes=4)
    assert queueing.next_pending(w.deps) is None
    w.clock.advance(minutes=2)
    assert queueing.next_pending(w.deps) is not None


def test_the_back_off_is_configurable() -> None:
    w = make_world("[review]\nretry_minutes = 30\n")
    queue_session(w)
    _fail_with(w, "boom")
    run_review(w.deps, "s1")
    w.clock.advance(minutes=29)
    assert queueing.next_pending(w.deps) is None
    w.clock.advance(minutes=2)
    assert queueing.next_pending(w.deps) is not None


def test_the_reasons_timeout_crashed_and_empty_reach_the_row() -> None:
    for code, text, subject in (
        (TIMED_OUT, "timed out", "timeout"),
        (139, "", "crashed"),
        (1, "", "empty"),
    ):
        w = make_world()
        queue_session(w)
        _fail_with(w, text, code)
        run_review(w.deps, "s1")
        assert [p.subject for p in problems.rows(w.deps)] == [subject]


def test_the_attempt_cap_still_ends_the_chain_after_the_back_off() -> None:
    w = make_world()
    queue_session(w)
    _fail_with(w, "boom")
    run_review(w.deps, "s1")
    w.clock.advance(minutes=6)
    run_review(w.deps, "s1")
    w.clock.advance(minutes=600)
    assert queueing.next_pending(w.deps) is None
    assert [p.code for p in problems.rows(w.deps)][-1] == "E_REVIEW_GIVEN_UP"
