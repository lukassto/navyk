# SPDX-License-Identifier: MIT
"""What `navyk doctor` and `navyk setup` say about automatic learning and the local scope."""

from datetime import datetime, timedelta

from navyk.app import queueing
from navyk.app.deps import Deps
from navyk.app.rulesets import local_roots
from navyk.core.models import TAINTED

_WRITES = ("create", "patch", "write_file", "memory")
_MODES = {"off": "automatic.off", "tainted": "automatic.tainted", "on": "automatic.on"}


def tainted_writes(deps: Deps, days: int) -> int:
    """Changes in the ledger from a tainted session in the last `days` days."""
    cutoff = deps.clock.now() - timedelta(days=days)
    count = 0
    for entry in deps.ledger.entries():
        try:
            fresh = datetime.fromisoformat(str(entry.get("at"))) >= cutoff
        except (ValueError, TypeError):  # a damaged or zone-less time counts as old
            continue
        if fresh and entry.get("provenance") == TAINTED and entry.get("action") in _WRITES:
            count += 1
    return count


def approval_lines(deps: Deps) -> list[str]:
    """The effective approval mode in plain words and, when automatic, recent tainted writes."""
    msg, s = deps.catalog.msg, deps.settings
    mode = s.string("policy.approval")
    lines = [msg(_MODES[mode])]
    days = s.number("problems.recent_days")
    found = tainted_writes(deps, days) if mode == "off" else 0
    if found:
        lines.append(msg("automatic.tainted_writes", count=found, days=days))
    return lines


def scope_line(deps: Deps, project: str | None = None) -> str:
    """The folders whose files count as local, or the project alone when there is no scope."""
    s = deps.settings
    where = project if project is not None else queueing.project_of(deps, {})
    roots = local_roots(s, where, deps.env.home(), deps.fs.resolve)
    if not roots:
        key = (
            "automatic.scope_none"
            if s.string("taint.local_scope") == "none"
            else "automatic.scope_project"
        )
        return deps.catalog.msg(key)
    return deps.catalog.msg("automatic.scope", folders=", ".join(roots))


def review_state(deps: Deps) -> str:
    """`on`, or why the background review is off: the switch in the config or the off-switch file."""
    msg = deps.catalog.msg
    if deps.fs.exists(deps.paths.off_switch):
        return msg("doctor.off_switch", file=deps.settings.string("files.off_switch"))
    return msg("doctor.on" if deps.settings.flag("review.enabled") else "doctor.off")


def review_off_line(deps: Deps) -> str | None:
    """A line for `navyk setup` when the review is off, so a default of on is not assumed."""
    if deps.settings.flag("review.enabled") and not deps.fs.exists(deps.paths.off_switch):
        return None
    return deps.catalog.msg("setup.review_off", state=review_state(deps))
