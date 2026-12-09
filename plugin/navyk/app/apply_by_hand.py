# SPDX-License-Identifier: MIT
"""`navyk apply`: judges the drafts of a queued session by hand, one run per session at a time."""

from navyk.app import lock, queueing
from navyk.app.apply_drafts import Applied
from navyk.app.deps import Deps
from navyk.app.review import apply_session
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok, Result, err


def apply_by_hand(deps: Deps, session_id: str) -> Result[Applied]:
    """Takes the pass lock first, so two runs never judge the same drafts twice.

    The session is read again under the lock: a run that finished a moment ago has already moved
    it out of the queue, and the second run reports that instead of writing every change again.
    """
    taken = lock.acquire(deps, f"apply {session_id}")
    if isinstance(taken, Err):
        busy = taken.failure.code is ErrorCode.REVIEW_BUSY
        return err(ErrorCode.APPLY_BUSY, session=session_id) if busy else taken
    try:
        row = queueing.find(deps, session_id)
        if row is None:
            return err(ErrorCode.APPLY_BUSY, session=session_id)
        return apply_session(deps, row)
    finally:
        lock.release(deps, taken.value)


def all_refused(done: Ok[Applied]) -> bool:
    """True when the drafts were judged and none of them was applied or staged."""
    outcomes = done.value.outcomes
    return bool(outcomes) and all(o.failure is not None for o in outcomes)
