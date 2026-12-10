# SPDX-License-Identifier: MIT
"""Reviewing one queued session: digest, reviewer, then the writer decides on the drafts."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from navyk.app import drafts as drafts_service
from navyk.app import evals, lock, probation, problems, queueing, seen
from navyk.app.apply_drafts import Applied, apply_drafts
from navyk.app.deps import Deps
from navyk.app.fsresult import write
from navyk.app.inventory import list_skills, overview
from navyk.app.pipeline import Context
from navyk.app.prompts import allowed_tools, review_prompt
from navyk.app.session_data import SessionData, load
from navyk.core.codes import ErrorCode
from navyk.core.failure import (
    AUTH,
    CRASHED,
    DENIED,
    EMPTY,
    ERROR,
    LIMIT,
    TIMEOUT,
    classify,
    reason_of,
)
from navyk.core.models import CLEAN, TAINTED, Provenance, QueueRow
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join
from navyk.core.problem import GIVEN_UP, RETRY
from navyk.core.result import Err, Ok, Result, err
from navyk.ports.process import TIMED_OUT, RunResult
from navyk.ports.reviewer import ReviewRequest


@dataclass(frozen=True)
class Passed:
    """One background pass: the review, the evals and the probation sweep."""

    review: Result[Applied]
    evals: tuple[str, ...] = ()
    probation: tuple[str, ...] = ()  # lines about skills the probation sweep archived


def _context(data: SessionData, seals: Mapping[str, str]) -> Context:
    prov = Provenance(TAINTED if data.facts.tainted else CLEAN, data.row.session_id, "review")
    return Context(data.row.project, prov, data.facts, data.ground, seals=seals)


def apply_session(deps: Deps, row: QueueRow, data: SessionData | None = None) -> Result[Applied]:
    """Judges the drafts of a session and marks it reviewed. Also used after a manual review."""
    loaded = Ok(data) if data else load(deps, row, overview(list_skills(deps, row.project)))
    if not isinstance(loaded, Ok):
        return loaded
    session = loaded.value
    # With a digest from this run the seals are its own. After a manual review they are the ones
    # stored when the digest was made, because the skills may have changed since.
    seals = session.seals if data else seen.saved(deps, row.session_id)
    folder = drafts_service.folder_for(deps, row.session_id)
    applied = apply_drafts(deps, folder, _context(session, seals))
    seen.forget(deps, row.session_id)
    note = ", ".join(sorted({o.status for o in applied.outcomes})) or queueing.NO_PROPOSALS
    # The transcript may have grown while it was read: count what was read, not what was queued.
    # The attempt count is the queue row's after `count_attempt`, not the copy from before the pass.
    queued = queueing.find(deps, row.session_id)
    marked = replace(
        row,
        tool_calls=session.facts.tool_calls,
        attempts=queued.attempts if queued else row.attempts,
    )
    stats = {**session.stats, "at": deps.now_iso(), **_outcome(applied)}
    queueing.mark_done(deps, marked, note, session.covered, session.total, stats)
    return Ok(applied)


def _outcome(applied: Applied) -> dict[str, Any]:
    """What the reviewer's drafts led to, as a count and codes only."""
    refused = sorted({str(o.failure.code) for o in applied.outcomes if o.failure})
    return {
        "drafts": sum(1 for o in applied.outcomes if o.status != "rejected"),
        "refused": refused,
    }


def _log(deps: Deps, name: str, stdout: str, stderr: str) -> None:
    deps.logs.write(f"{name}.review.log", f"{stdout}\n{stderr}\n")


def _request(deps: Deps, row: QueueRow, digest_path: str, folder: str) -> ReviewRequest:
    s = deps.settings
    return ReviewRequest(
        command=s.string("review.claude_command"),
        prompt=review_prompt(deps, row, digest_path, folder),
        model=s.string("review.model"),
        max_turns=s.number("review.max_turns"),
        allowed_tools=allowed_tools(deps, folder),
        cwd=row.project,
        env={
            **deps.env.all(),
            s.string("env.child"): "1",
            s.string("env.project_dir"): row.project,
        },
        timeout=s.number("review.timeout_seconds"),
    )


def _precheck(deps: Deps, session_id: str) -> Result[QueueRow]:
    s = deps.settings
    row = queueing.find(deps, session_id)
    if row is None:
        return err(ErrorCode.QUEUE_EMPTY)
    if not s.flag("review.enabled") or deps.fs.exists(deps.paths.off_switch):
        return err(ErrorCode.REVIEW_OFF)
    if not deps.reviewer.available(s.string("review.claude_command")):
        return err(ErrorCode.REVIEW_NO_CLAUDE)
    return Ok(row)


def _cause(deps: Deps, result: RunResult, folder: str) -> str:
    """`limit`, `auth`, `denied` or empty. A clean exit only counts when no draft was written.

    A login pattern counts only for a failed run: an honest review of a session about logins
    may use the words, and it must not be held back as a failure.
    """
    if result.returncode == 0 and deps.fs.list_dir(folder):
        return ""
    s = deps.settings
    return classify(
        f"{result.stdout}\n{result.stderr}",
        s.words("review.limit_patterns"),
        s.words("review.denied_patterns"),
        s.words("review.auth_patterns") if result.returncode else (),
    )


_CAUSE_CODES = {
    LIMIT: ErrorCode.REVIEW_LIMIT,
    AUTH: ErrorCode.REVIEW_AUTH,
    DENIED: ErrorCode.REVIEW_DENIED,
}
_REASONS = {
    TIMEOUT: "review_reason.timeout",
    CRASHED: "review_reason.crashed",
    EMPTY: "review_reason.empty",
    ERROR: "review_reason.error",
}


def _stopped(deps: Deps, row: QueueRow, result: RunResult, folder: str) -> Err | None:
    """The failure of a reviewer run, or None when it did its work."""
    cause = _cause(deps, result, folder)
    if cause:
        code = _CAUSE_CODES[cause]
        failure = err(code, session=row.session_id)
        after = queueing.defer(deps, row.session_id, cause)
        capped = after is not None and after.deferred >= deps.settings.number(
            "review.max_deferrals"
        )
        problems.record(
            deps,
            "review",
            failure.failure,
            session=row.session_id,
            attempt=after.deferred if after else 0,
            outcome=GIVEN_UP if capped else RETRY,
        )
        return failure
    if result.returncode == 0:
        return None
    why = reason_of(result.returncode, f"{result.stdout}{result.stderr}", TIMED_OUT)
    failure = err(
        ErrorCode.REVIEW_FAILED,
        session=row.session_id,
        status=result.returncode,
        reason=deps.catalog.msg(_REASONS[why]),
    )
    after = queueing.find(deps, row.session_id)
    gone = after is not None and queueing.given_up(deps, after)
    if not gone:
        queueing.back_off(deps, row.session_id)
    problems.record(
        deps,
        "review",
        failure.failure,
        session=row.session_id,
        attempt=after.attempts if after else 0,
        outcome=GIVEN_UP if gone else RETRY,
        subject=why,
    )
    if gone:
        problems.record(
            deps,
            "review",
            err(
                ErrorCode.REVIEW_GIVEN_UP,
                session=row.session_id,
                attempts=after.attempts if after else 0,
            ).failure,
            session=row.session_id,
            attempt=after.attempts if after else 0,
            outcome=GIVEN_UP,
        )
    return failure


def _review_locked(deps: Deps, row: QueueRow, token: str) -> Result[Applied]:
    queueing.count_attempt(deps, row.session_id)
    data = load(deps, row, overview(list_skills(deps, row.project)))
    if not isinstance(data, Ok):
        return data
    digest_path = join(deps.paths.digests, f"{row.session_id}.md")
    folder = drafts_service.folder_for(deps, row.session_id)
    ready = drafts_service.prepare(deps, folder)
    if not isinstance(ready, Ok):
        return ready
    written = write(deps.fs, digest_path, data.value.digest, PRIVATE_FILE)
    if not isinstance(written, Ok):
        return written
    lock.refresh(deps, token)
    result = deps.reviewer.run(_request(deps, row, digest_path, folder))
    _log(deps, row.session_id, result.stdout, result.stderr)
    stopped = _stopped(deps, row, result, folder)
    if stopped is not None:
        return stopped
    done = apply_session(deps, row, data.value)
    deps.fs.remove(digest_path)
    return done


def run_pass(deps: Deps, session_id: str, *, evaluate: bool = True) -> Passed:
    """One pass under the lock: review, then evaluate new skills, so evals never run unlocked.

    A failed run leaves the session queued, up to the attempt cap. A lock that cannot be taken for
    a reason other than another pass counts as an attempt too, or the chain of spawned passes
    would never end.
    """
    row = _precheck(deps, session_id)
    if not isinstance(row, Ok):
        return Passed(row)
    taken = lock.acquire(deps, f"review {session_id}")
    if isinstance(taken, Err):
        if taken.failure.code is not ErrorCode.REVIEW_BUSY:
            queueing.count_attempt(deps, session_id)
        return Passed(taken)
    token = taken.value
    try:
        reviewed = _review_locked(deps, row.value, token)
        lines = evals.run_pending(deps, lambda: lock.refresh(deps, token)) if evaluate else []
        swept = probation.lines(deps, probation.sweep(deps, row.value.project))
        return Passed(reviewed, tuple(lines), tuple(swept))
    finally:
        lock.release(deps, token)


def run_review(deps: Deps, session_id: str) -> Result[Applied]:
    """The review alone, under the lock."""
    return run_pass(deps, session_id, evaluate=False).review
