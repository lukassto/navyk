# SPDX-License-Identifier: MIT
"""`navyk doctor`: the state of the installation as plain text."""

from navyk.app import automatic, health, owner, queueing, recall_search, skills_folder, staging
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.paths import has_component
from navyk.core.pyversion import show
from navyk.core.result import Failure, err


def failure_report(catalog: Catalog, failure: Failure) -> str:
    return "\n".join([catalog.msg("doctor.config_invalid"), catalog.describe(failure)])


def _recall_line(deps: Deps) -> str:
    """Off, or on with the number of sessions and how a search ranks."""
    msg = deps.catalog.msg
    found = recall_search.status(deps)
    if not found.enabled:
        return msg("doctor.recall_off")
    if found.stats is None:
        return msg("doctor.recall_broken", detail=found.problem)
    how = msg("recall.fts5" if found.stats.fts5 else "recall.scan")
    return msg("doctor.recall_on", count=found.stats.sessions, how=how)


def _drafts_line(deps: Deps) -> str:
    """The effective drafts folder, or the failure when Claude Code would deny writes there."""
    folder = deps.settings.string("paths.claude_folder")
    if has_component(deps.paths.drafts, folder):
        return deps.catalog.describe(
            err(ErrorCode.DRAFTS_IN_CLAUDE, path=deps.paths.drafts, folder=folder).failure
        )
    return deps.catalog.msg("doctor.drafts", path=deps.paths.drafts)


def report(deps: Deps) -> str:
    msg, s = deps.catalog.msg, deps.settings
    reviewed = deps.queue.reviewed()
    last = max((str(r.get("reviewed_at", "")) for r in reviewed), default="") or msg("doctor.never")
    has_config = deps.fs.is_file(deps.paths.config)
    claude = s.string("review.claude_command")
    upcoming = queueing.next_pending(deps)
    found, floor = deps.env.python_version(), deps.python_floor
    old = [msg("doctor.python_old", found=show(found), floor=show(floor))] if found < floor else []
    owner_line = (
        msg("doctor.owner_on", count=owner.valid_count(deps))
        if s.flag("approval.require_owner")
        else msg("doctor.owner_off")
    )
    lines = [
        msg("doctor.version", version=deps.version),
        msg("doctor.python", found=show(found), floor=show(floor)),
        *old,
        msg("doctor.home", path=deps.paths.home),
        _drafts_line(deps),
        msg(
            "doctor.config_ok",
            path=deps.paths.config,
            state=msg("doctor.present" if has_config else "doctor.absent"),
        ),
        msg(
            "doctor.review",
            state=msg("doctor.on" if s.flag("review.enabled") else "doctor.off"),
            approval=s.string("policy.approval"),
            claude=msg("doctor.found" if deps.reviewer.available(claude) else "doctor.missing"),
        ),
        *automatic.approval_lines(deps),
        automatic.scope_line(deps),
        _recall_line(deps),
        owner_line,
        msg("doctor.queue", count=len(deps.queue.rows())),
        msg("doctor.last_review", when=last),
        msg("doctor.staged", count=len(staging.pending(deps))),
        msg("doctor.ledger", count=len(deps.ledger.entries())),
        msg("doctor.next", project=upcoming.project if upcoming else "-"),
        *health.lines(deps),
    ]
    created = skills_folder.note_for_here(deps)
    lines += [created] if created else []
    return "\n".join(lines)
