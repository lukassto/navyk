# SPDX-License-Identifier: MIT
"""`navyk explain`: runs the review's pure steps on one session and reports numbers, no text.

Nothing is written: no queue change, no problem record, no digest file, no model call.
"""

from navyk.app import queueing, session_data
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills, overview
from navyk.app.rulesets import digest_limits
from navyk.core import explain
from navyk.core.codes import ErrorCode
from navyk.core.digest import count_calls
from navyk.core.explain import DigestNumbers, QueueState, Report
from navyk.core.models import QueueRow
from navyk.core.paths import join, within
from navyk.core.recall import session_cwd
from navyk.core.result import Ok, Result, err
from navyk.core.transcript import entries

_SUFFIX = ".jsonl"


def _roots(deps: Deps) -> list[str]:
    """Where transcripts may live: the configured projects folder, and the default one.

    A relocated NAVYK_HOME moves the configured folder below the navyk home, but Claude Code keeps
    writing transcripts to its own folder below the user's home, so both are searched.
    """
    default = join(deps.env.home(), deps.settings.string("paths.projects_default"))
    roots = [deps.fs.resolve(deps.paths.projects), deps.fs.resolve(default)]
    return list(dict.fromkeys(roots))


def _known_transcript(deps: Deps, session: str) -> str:
    """The transcript path the queue or the reviewed list recorded for a session, if it exists."""
    queued = queueing.find(deps, session)
    paths = [queued.transcript_path] if queued else []
    paths += [
        str(r.get("transcript_path", ""))
        for r in deps.queue.reviewed()
        if r.get("session_id") == session
    ]
    return next((p for p in paths if p and deps.fs.is_file(p)), "")


def locate(deps: Deps, target: str) -> Result[tuple[str, str]]:
    """(session id, transcript path) of a session id or a transcript path."""
    roots = _roots(deps)
    if "/" in target or target.endswith(_SUFFIX):
        resolved = deps.fs.resolve(target)
        if not any(within(root, resolved) for root in roots):
            return err(ErrorCode.EXPLAIN_OUTSIDE, path=target)
        if not deps.fs.is_file(target):
            return err(ErrorCode.EXPLAIN_NOT_FOUND, session=target)
        return Ok((target.rsplit("/", 1)[-1].removesuffix(_SUFFIX), target))
    known = _known_transcript(deps, target)
    if known:
        return Ok((target, known))
    for root in roots:
        for folder in deps.fs.list_dir(root):
            path = join(root, folder, target + _SUFFIX)
            if deps.fs.is_file(path):
                return Ok((target, path))
    return err(ErrorCode.EXPLAIN_NOT_FOUND, session=target)


def _queue_state(deps: Deps, session: str) -> QueueState:
    s = deps.settings
    row = queueing.find(deps, session)
    done = next((r for r in deps.queue.reviewed() if r.get("session_id") == session), None)
    note = str(done.get("note", "")) if done else ""
    return QueueState(
        queued=row is not None,
        attempts=row.attempts if row else 0,
        max_attempts=s.number("review.max_attempts"),
        deferred=row.deferred if row else 0,
        max_deferrals=s.number("review.max_deferrals"),
        defer_reason=row.defer_reason if row else "",
        retry_after=row.retry_after if row else "",
        reviewed=done is not None,
        note=note,
        reviewed_at=str(done.get("reviewed_at", "")) if done else "",
        reviewed_calls=int(done.get("tool_calls", 0)) if done else 0,
        no_proposals=note == queueing.NO_PROPOSALS,
    )


def _row(deps: Deps, session: str, path: str, cwd: str, total: int) -> QueueRow:
    queued = queueing.find(deps, session)
    if queued:
        return queued
    project = deps.fs.resolve(cwd) if cwd else queueing.project_of(deps, {})
    # A reviewed session that grew is continued after what was covered, so show that part.
    covered = queueing.covered_calls(deps, session)
    start = covered if 0 < covered < total else 0
    return QueueRow(session, project, path, 0, "", cwd=cwd, reviewed_tool_calls=start)


def explain_session(deps: Deps, target: str) -> Result[Report]:
    found = locate(deps, target)
    if not isinstance(found, Ok):
        return found
    session, path = found.value
    lines = session_data.read_lines(deps, path)
    if not isinstance(lines, Ok):
        return lines
    parsed = list(entries(lines.value))
    row = _row(deps, session, path, session_cwd(parsed), count_calls(parsed))
    skills = overview(list_skills(deps, row.project))
    data = session_data.assemble(deps, row, skills, parsed, record=False)
    s = deps.settings
    limits = digest_limits(s)
    window = explain.count_window(
        lines.value, parsed, limits.summary_prefix, data.total, s.number("evidence.min_chars")
    )
    st = data.stats
    numbers = DigestNumbers(
        chars=st["chars"],
        max_chars=limits.max_chars,
        skills_chars=data.skills_chars,
        owner_window=st["owner_window"],
        owner_kept=st["owner_kept"],
        owner_clipped=st["owner_clipped"],
        omitted=st["omitted"],
        summaries_skipped=st["summaries"],
        first_call=row.reviewed_tool_calls,
        last_call=data.covered,
        total_calls=data.total,
    )
    queue = _queue_state(deps, session)
    short = window.tool_calls < s.number("review.min_tool_calls")
    enabled = s.flag("review.enabled") and not deps.fs.exists(deps.paths.off_switch)
    step, params = explain.next_step(queue, session, short=short, review_enabled=enabled)
    verdict = explain.verdict(
        window,
        numbers,
        min_tool_calls=s.number("review.min_tool_calls"),
        tainted=data.facts.tainted,
    )
    return Ok(
        Report(
            session=session,
            window=window,
            subagents_found=data.subagents[0],
            subagents_lost=data.subagents[1],
            digest=numbers,
            taint=data.facts.untrusted,
            local=data.facts.local,
            approval=s.string("policy.approval"),
            queue=queue,
            min_tool_calls=s.number("review.min_tool_calls"),
            review_enabled=enabled,
            mid_session=s.flag("review.mid_session"),
            verdict=verdict,
            next_step=step,
            next_params=params,
        )
    )
