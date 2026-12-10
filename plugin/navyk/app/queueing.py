# SPDX-License-Identifier: MIT
"""The queue of finished sessions: what gets in, what is next, what counts as reviewed."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import timedelta
from typing import Any

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.app.rulesets import taint_rules
from navyk.core.codes import ErrorCode
from navyk.core.failure import DENIED
from navyk.core.models import QueueRow
from navyk.core.paths import has_component
from navyk.core.result import Err, Ok, Result, err
from navyk.core.transcript import Summary, summarize

# The note of a reviewed session whose review wrote no proposal. `navyk requeue` looks for it.
NO_PROPOSALS = "no proposals"


def project_of(deps: Deps, payload: Mapping[str, Any]) -> str:
    """The project is the folder Claude Code was started in."""
    explicit = deps.env.get(deps.settings.string("env.project_dir"))
    return deps.fs.resolve(explicit or str(payload.get("cwd") or "") or deps.env.cwd())


def summarize_file(
    deps: Deps, path: str, project: str, payload: Mapping[str, Any], markers: tuple[str, ...]
) -> Result[Summary]:
    """Summarizes a transcript as a stream, up to `review.tool_call_cap` tool calls."""
    s = deps.settings
    taint = taint_rules(
        s, project, deps.env.home(), resolve=deps.fs.resolve, raw=(str(payload.get("cwd") or ""),)
    )
    cap = s.number("review.tool_call_cap")
    return fsresult.read_through(deps.fs, path, lambda lines: summarize(lines, taint, markers, cap))


def _skip(deps: Deps, summary: Summary, session: str) -> Err | None:
    """Why a summarized session is not queued, if it is not."""
    if summary.is_review:
        return err(ErrorCode.QUEUE_REVIEW_SESSION)
    if summary.tool_calls < deps.settings.number("review.min_tool_calls"):
        return err(ErrorCode.QUEUE_SHORT, calls=summary.tool_calls)
    if covered_calls(deps, session) >= summary.tool_calls:
        return err(ErrorCode.QUEUE_SEEN)
    return None


def covered_calls(deps: Deps, session: str) -> int:
    """Tool calls the reviews of a session covered so far, 0 for a session never reviewed.

    The reviewed row's `tool_calls` has always held this number. Rows written before 0.3.2 hold a
    stale pass offset in `reviewed_tool_calls` (a multiple of the pass size), so it is not read.
    """
    done = next((r for r in deps.queue.reviewed() if r.get("session_id") == session), None)
    return int(done.get("tool_calls", 0)) if done else 0


def enqueue(deps: Deps, payload: Mapping[str, Any]) -> Result[QueueRow]:
    """Queues a finished session that is long enough. A skip is an error code, not a failure."""
    s = deps.settings
    transcript = str(payload.get("transcript_path") or "")
    session = str(payload.get("session_id") or "")
    if not session or not deps.fs.is_file(transcript):
        return err(ErrorCode.QUEUE_NO_TRANSCRIPT)
    if deps.env.get(s.string("env.child")):
        return err(ErrorCode.QUEUE_REVIEW_SESSION)
    project = project_of(deps, payload)
    found = summarize_file(deps, transcript, project, payload, s.words("review.session_markers"))
    if not isinstance(found, Ok):
        return found
    summary = found.value
    skipped = _skip(deps, summary, session)
    rows = [r for r in deps.queue.rows() if r.session_id != session]
    if skipped is None and len(rows) >= s.number("review.queue_max"):
        skipped = err(ErrorCode.QUEUE_FULL)
    if skipped:
        return skipped
    row = QueueRow(
        session_id=session,
        project=project,
        transcript_path=transcript,
        tool_calls=summary.tool_calls,
        ended_at=deps.now_iso(),
        cwd=str(payload.get("cwd") or ""),
        started_at=summary.first_ts,
        title=summary.title[:120],
        reviewed_tool_calls=covered_calls(deps, session),
        untrusted_sources=summary.untrusted,
        local_sources=summary.local,
    )
    deps.queue.save([*rows, row])
    return Ok(row)


def release_moved_denials(deps: Deps) -> None:
    """Ends the wait of a denied review when its drafts folder changed and is now usable.

    A denial caused by the drafts location must not hold a session back once the location is
    valid. A limit deferral, and a denial at the folder still in use, keep their wait.
    """
    if has_component(deps.paths.drafts, deps.settings.string("paths.claude_folder")):
        return
    rows = deps.queue.rows()
    if not any(_moved(deps, r) for r in rows):
        return
    deps.queue.save(
        [
            replace(r, retry_after="", defer_reason="", defer_drafts="", deferred=0)
            if _moved(deps, r)
            else r
            for r in rows
        ]
    )


def _moved(deps: Deps, row: QueueRow) -> bool:
    return row.defer_reason == DENIED and row.defer_drafts != deps.paths.drafts


def next_pending(deps: Deps) -> QueueRow | None:
    release_moved_denials(deps)
    rows = sorted(deps.queue.rows(), key=lambda r: r.ended_at)
    return next((r for r in rows if _eligible(deps, r)), None)


def _eligible(deps: Deps, row: QueueRow) -> bool:
    """Not given up, not past the deferral cap, and not backing off from a limit."""
    if exhausted(deps, row):
        return False
    return not row.retry_after or row.retry_after <= deps.now_iso()


def given_up(deps: Deps, row: QueueRow) -> bool:
    return row.attempts >= deps.settings.number("review.max_attempts")


def exhausted(deps: Deps, row: QueueRow) -> bool:
    """A row no automatic pass will pick up again: only `navyk retry` revives it."""
    return given_up(deps, row) or row.deferred >= deps.settings.number("review.max_deferrals")


def stuck(deps: Deps) -> dict[str, int]:
    """Queued sessions that wait because of a limit or a denial, by reason."""
    counts: dict[str, int] = {}
    for row in deps.queue.rows():
        if row.defer_reason:
            counts[row.defer_reason] = counts.get(row.defer_reason, 0) + 1
    return counts


def defer(deps: Deps, session_id: str, reason: str) -> QueueRow | None:
    """A review that a limit or a denial stopped: give the attempt back and back off."""
    wait = timedelta(minutes=deps.settings.number("review.deferral_minutes"))
    found: QueueRow | None = None
    rows: list[QueueRow] = []
    for old in deps.queue.rows():
        r = old
        if old.session_id == session_id:
            r = replace(
                old,
                attempts=max(0, old.attempts - 1),
                deferred=old.deferred + 1,
                defer_reason=reason,
                defer_drafts=deps.paths.drafts,
                retry_after=(deps.clock.now() + wait).replace(microsecond=0).isoformat(),
            )
            found = r
        rows.append(r)
    deps.queue.save(rows)
    return found


def back_off(deps: Deps, session_id: str) -> None:
    """Holds a session whose review failed for `review.retry_minutes`, attempts stay counted."""
    wait = timedelta(minutes=deps.settings.number("review.retry_minutes"))
    until = (deps.clock.now() + wait).replace(microsecond=0).isoformat()
    deps.queue.save(
        [
            replace(r, retry_after=until) if r.session_id == session_id else r
            for r in deps.queue.rows()
        ]
    )


def reset(deps: Deps, session_id: str) -> bool:
    """Gives a queued session its attempts back, for `navyk retry`."""
    rows = deps.queue.rows()
    if not any(r.session_id == session_id for r in rows):
        return False
    deps.queue.save(
        [
            replace(r, attempts=0, deferred=0, retry_after="", defer_reason="")
            if r.session_id == session_id
            else r
            for r in rows
        ]
    )
    return True


def find(deps: Deps, session_id: str) -> QueueRow | None:
    return next((r for r in deps.queue.rows() if r.session_id == session_id), None)


def count_attempt(deps: Deps, session_id: str) -> None:
    deps.queue.save(
        [
            replace(r, attempts=r.attempts + 1) if r.session_id == session_id else r
            for r in deps.queue.rows()
        ]
    )


def mark_done(
    deps: Deps,
    row: QueueRow,
    note: str,
    covered: int | None = None,
    total: int = 0,
    stats: Mapping[str, Any] | None = None,
) -> None:
    """Moves a session to the reviewed list. A resumed session may come back later.

    A pass reviews at most `review.pass_tool_calls` new tool calls. When `covered` is short of
    `total`, the rest of the session goes back into the queue and the next pass continues there.
    """
    reached = row.tool_calls if covered is None else covered
    queued = [r for r in deps.queue.rows() if r.session_id == row.session_id]
    rest = [r for r in deps.queue.rows() if r.session_id != row.session_id]
    # A session that ended while a pass was still reading it was queued again with its full
    # length. That row must not vanish with the one this pass finishes: its tail is still unread.
    total = max([total, *(r.tool_calls for r in queued)])
    if total > reached:
        rest.append(replace(row, tool_calls=total, reviewed_tool_calls=reached, attempts=0))
    deps.queue.save(rest)
    old = deps.queue.reviewed()
    kept = [r for r in old if r.get("session_id") != row.session_id]
    # `reviewed_tool_calls` is what the reviews covered, the same as `tool_calls` (kept for old
    # readers). `attempts` is what the finishing pass needed, so the row is no stale copy of the
    # queue row from before the pass.
    done = {
        **row.to_json(),
        "tool_calls": reached,
        "reviewed_tool_calls": reached,
        "reviewed_at": deps.now_iso(),
        "note": note,
    }
    if stats is not None:
        # One entry per pass, so a session read in several passes keeps all of them.
        before: object = next(
            (r.get("passes") for r in old if r.get("session_id") == row.session_id), []
        )
        keep = deps.settings.number("review.pass_stats_keep")
        done["passes"] = [*(before if isinstance(before, list) else []), dict(stats)][-keep:]
    cap = deps.settings.number("review.reviewed_max")
    deps.queue.save_reviewed([*kept, done][-cap:])


def pending_for(deps: Deps, project: str) -> int:
    return sum(1 for r in deps.queue.rows() if r.project == project)
