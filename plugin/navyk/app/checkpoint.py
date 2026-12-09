# SPDX-License-Identifier: MIT
"""Stop and PreCompact hooks: review a long session before it ends (off by default)."""

from collections.abc import Mapping
from typing import Any

from navyk.app import catchup, launcher, queueing
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from navyk.core.result import Ok, Result, err

COMPACT_EVENT = "PreCompact"


def _reviewed_so_far(deps: Deps, session: str) -> int:
    done = next((r for r in deps.queue.reviewed() if r.get("session_id") == session), {})
    queued = queueing.find(deps, session)
    return max(int(done.get("tool_calls", 0)), queued.tool_calls if queued else 0)


def checkpoint(deps: Deps, payload: Mapping[str, Any], event: str) -> Result[QueueRow]:
    """Queues the running session once enough new tool calls arrived, and always at a compaction."""
    s = deps.settings
    if not s.flag("review.mid_session"):
        return err(ErrorCode.REVIEW_OFF)
    transcript = str(payload.get("transcript_path") or "")
    if not deps.fs.is_file(transcript):
        return err(ErrorCode.QUEUE_NO_TRANSCRIPT)
    project = queueing.project_of(deps, payload)
    found = queueing.summarize_file(deps, transcript, project, payload, ())
    if not isinstance(found, Ok):
        return found
    calls = found.value.tool_calls
    new_calls = calls - _reviewed_so_far(deps, str(payload.get("session_id") or ""))
    if new_calls <= 0 or (
        event != COMPACT_EVENT and new_calls < s.number("review.mid_session_every")
    ):
        return err(ErrorCode.QUEUE_SHORT, calls=new_calls)
    catchup.run(deps, project, str(payload.get("session_id") or ""))
    queued = queueing.enqueue(deps, payload)
    if isinstance(queued, Ok):
        launcher.spawn_review(deps, queued.value)
    return queued
