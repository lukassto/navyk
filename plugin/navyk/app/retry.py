# SPDX-License-Identifier: MIT
"""`navyk retry`: give a stuck session its attempts back and start its review."""

from navyk.app import launcher, queueing
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from navyk.core.result import Ok, Result, err


def retry(deps: Deps, session_id: str) -> Result[QueueRow]:
    """Resets the counters and starts the review. The pass lock and the off-switch still apply.

    When another pass runs, the session stays queued with fresh attempts and the next start
    picks it up. The reset is a ledger entry like every other decision.
    """
    if not queueing.reset(deps, session_id):
        return err(ErrorCode.RETRY_NOT_FOUND, session=session_id)
    row = queueing.find(deps, session_id)
    if row is None:
        return err(ErrorCode.RETRY_NOT_FOUND, session=session_id)
    deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "retry",
            "label": session_id,
            "project": row.project,
            "source": "owner",
            "session": session_id,
        }
    )
    launcher.spawn_review(deps, row)
    return Ok(row)
