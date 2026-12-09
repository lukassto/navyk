# SPDX-License-Identifier: MIT
"""`navyk requeue --all-since`: review again the sessions that an earlier bug reviewed for nothing.

Before reviewers wrote their drafts outside the `.claude` folder, a denied write left a session
marked reviewed with "no proposals". Those cannot be told apart from honest empty reviews, so the
owner names a date and every such session since then is queued once more.
"""

from dataclasses import replace
from datetime import date

from navyk.app import launcher, queueing
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from navyk.core.result import Ok, Result, err


def _candidates(deps: Deps, since: str) -> list[QueueRow]:
    queued = {r.session_id for r in deps.queue.rows()}
    found: list[QueueRow] = []
    for done in deps.queue.reviewed():
        row = QueueRow.from_json(done)
        if (
            row is not None
            and done.get("note") == queueing.NO_PROPOSALS
            and str(done.get("reviewed_at", "")) >= since
            and row.session_id not in queued
            and deps.fs.is_file(row.transcript_path)
        ):
            found.append(replace(row, reviewed_tool_calls=0, attempts=0, deferred=0))
    return found


def requeue_since(deps: Deps, since: str) -> Result[list[QueueRow]]:
    """Queues every session reviewed without proposals on or after `since` (YYYY-MM-DD).

    The whole transcript is read again. The queue limit still applies. The start of the first
    review respects the pass lock and the off-switch, like `navyk retry`.
    """
    try:
        day = date.fromisoformat(since).isoformat()
    except ValueError:
        return err(ErrorCode.REQUEUE_DATE, date=since)
    rows = deps.queue.rows()
    room = max(0, deps.settings.number("review.queue_max") - len(rows))
    added = _candidates(deps, day)[:room]
    deps.queue.save([*rows, *added])
    for row in added:
        deps.ledger.append(
            {
                "at": deps.now_iso(),
                "action": "requeue",
                "label": row.session_id,
                "project": row.project,
                "source": "owner",
                "session": row.session_id,
            }
        )
    if added:
        launcher.spawn_next(deps)
    return Ok(added)
