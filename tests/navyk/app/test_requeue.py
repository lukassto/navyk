# SPDX-License-Identifier: MIT
"""`navyk requeue --all-since`: sessions reviewed for nothing by the old drafts bug go back."""

from navyk.app import queueing, requeue
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.scenes import queue_session
from tests.fakes.world import World, make_world


def _reviewed(w: World, session: str, note: str, at: str) -> None:
    queueing.mark_done(w.deps, queue_session(w, session=session), note)
    w.queue.done = [
        {**d, "reviewed_at": at} if d["session_id"] == session else d for d in w.queue.done
    ]


def test_only_empty_reviews_since_the_date_are_queued_again() -> None:
    w = make_world()
    _reviewed(w, "old", queueing.NO_PROPOSALS, "2026-11-01T10:00:00+00:00")
    _reviewed(w, "new", queueing.NO_PROPOSALS, "2026-12-03T10:00:00+00:00")
    _reviewed(w, "useful", "applied", "2026-12-03T10:00:00+00:00")
    done = requeue.requeue_since(w.deps, "2026-12-01")
    assert isinstance(done, Ok)
    assert [r.session_id for r in done.value] == ["new"]
    row = queueing.find(w.deps, "new")
    assert row is not None
    assert (row.reviewed_tool_calls, row.attempts, row.deferred) == (0, 0, 0)
    assert w.ledger.rows[-1]["action"] == "requeue"
    assert len(w.runner.detached) == 1  # the first review starts


def test_a_bad_date_is_an_error_code() -> None:
    w = make_world()
    done = requeue.requeue_since(w.deps, "yesterday")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.REQUEUE_DATE


def test_missing_transcripts_and_queued_sessions_are_skipped_and_the_queue_limit_holds() -> None:
    w = make_world("[review]\nqueue_max = 1\n")
    for name in ("a", "b", "gone"):
        _reviewed(w, name, queueing.NO_PROPOSALS, "2026-12-03T10:00:00+00:00")
    w.fs.files.pop("/state/projects/-work-project/gone.jsonl")
    done = requeue.requeue_since(w.deps, "2026-12-01")
    assert isinstance(done, Ok)
    assert [r.session_id for r in done.value] == ["a"]
    again = requeue.requeue_since(w.deps, "2026-12-01")
    assert isinstance(again, Ok)
    assert again.value == []
