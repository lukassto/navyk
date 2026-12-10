# SPDX-License-Identifier: MIT
"""The SessionStart hook: the short rule, and a notice of what happened since last time."""

from datetime import datetime, timedelta
from typing import Any

from navyk.app import (
    announce,
    catchup,
    fsresult,
    housekeeping,
    launcher,
    owner,
    probation,
    queueing,
    skill_context,
    staging,
)
from navyk.app.deps import Deps
from navyk.app.rule_votes import flagged
from navyk.core import probation as probation_core
from navyk.core.models import TAINTED
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join, project_paths, slug
from navyk.core.result import Ok

_WRITES = ("create", "patch", "write_file", "memory")
_JOIN = " \u00b7 "
_STUCK = {
    "denied": "notice.stuck_denied",
    "auth": "notice.stuck_auth",
    "limit": "notice.stuck_limit",
}
_GROUPS = (
    ("notice.created", ("create",)),
    ("notice.updated", ("patch", "write_file")),
    ("notice.archived", ("archive",)),
    ("notice.remembered", ("memory",)),
)


def _stamp(deps: Deps, kind: str, project: str) -> str:
    return join(deps.paths.curated, f"{kind}-{slug(project)}")


def _read_time(deps: Deps, path: str) -> datetime | None:
    text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
    if not isinstance(text, Ok):
        return None
    try:
        return datetime.fromisoformat(text.value.strip())
    except ValueError:
        return None


def _after(at: object, seen: datetime | None) -> bool:
    """Whether a ledger time is newer than the last notice. A damaged time counts as old."""
    if not isinstance(at, str):
        return False
    try:
        moment = datetime.fromisoformat(at)
    except ValueError:
        return False
    try:
        return seen is None or moment > seen
    except TypeError:  # a time without a zone cannot be compared with one that has it
        return False


def _tainted_ids(deps: Deps, project: str, seen: datetime | None) -> list[str]:
    """Ledger ids of changes since the last notice that came from a tainted session."""
    return [
        str(e.get("id"))
        for e in deps.ledger.entries()
        if e.get("project") == project
        and e.get("provenance") == TAINTED
        and e.get("action") in _WRITES
        and _after(e.get("at"), seen)
    ]


def _watched(deps: Deps, project: str, seen: datetime | None) -> list[str]:
    """Skills the probation sweep archived or found harmful since the last notice, and why."""
    keys = {"archive": "notice.probation_archived", "probation_flag": "notice.probation_flagged"}
    found: list[str] = []
    for e in deps.ledger.entries():
        key = keys.get(str(e.get("action")))
        if (
            key
            and e.get("project") == project
            and e.get("source") == "probation"
            and _after(e.get("at"), seen)
        ):
            codes = tuple(str(c) for c in e.get("reasons") or [])
            reasons = probation_core.reasons_text(deps.catalog, codes)
            found.append(deps.catalog.msg(key, name=e.get("label"), reasons=reasons))
    return found


def _gone(deps: Deps, project: str, entry: dict[str, Any]) -> bool:
    """A created or patched skill that no longer exists (rolled back, archived since)."""
    if entry.get("action") not in ("create", "patch", "write_file"):
        return False
    skills = project_paths(project, deps.settings, deps.env.home()).skills
    return not deps.fs.is_dir(join(skills, str(entry.get("label"))))


def _changes(deps: Deps, project: str) -> str:
    """What background passes did in this project since the last notice."""
    seen_path = join(deps.paths.seen, slug(project))
    seen = _read_time(deps, seen_path)
    groups: dict[str, list[str]] = {
        "create": [],
        "patch": [],
        "write_file": [],
        "archive": [],
        "memory": [],
    }
    entries = deps.ledger.entries()
    undone = {e.get("rollback_of") for e in entries if e.get("rollback_of") is not None}
    for entry in entries:
        at = entry.get("at")
        if entry.get("id") in undone or _gone(deps, project, entry):
            continue
        if entry.get("project") != project or entry.get("source") not in (
            "review",
            "curator",
            "eval",
        ):
            continue
        if entry.get("action") in groups and _after(at, seen):
            groups[str(entry["action"])].append(str(entry.get("label")))
    watched = _watched(deps, project, seen)
    fsresult.write(deps.fs, seen_path, deps.now_iso() + "\n", PRIVATE_FILE)
    parts: list[str] = [*watched]
    marked = _tainted_ids(deps, project, seen)
    for key, actions in _GROUPS:
        names = list(dict.fromkeys(n for action in actions for n in groups[action]))
        if names:
            parts.append(deps.catalog.msg(key, names=", ".join(names)))
    if marked:
        parts.append(deps.catalog.msg("notice.tainted", ids=", ".join(marked)))
    return _JOIN.join(parts)


def _weekly(deps: Deps, project: str, now: datetime) -> list[str]:
    """Starts the automatic curator weekly and reminds of the manual one for own skills."""
    s = deps.settings
    interval = timedelta(days=s.number("curator.interval_days"))
    auto = _stamp(deps, "auto", project)
    last_auto = _read_time(deps, auto)
    automatic = s.flag("curator.auto_archive") or s.flag("curator.auto_consolidate")
    due = last_auto is None or now - last_auto >= interval
    if automatic and due and deps.fs.is_dir(join(project, s.string("paths.skills_dir"))):
        fsresult.write(deps.fs, auto, now.isoformat() + "\n", PRIVATE_FILE)
        if last_auto is not None:  # the first run only starts the clock
            launcher.spawn_curate(deps, project)
    manual, parts = _stamp(deps, "manual", project), []
    last = _read_time(deps, manual)
    if last is None:
        fsresult.write(deps.fs, manual, now.isoformat() + "\n", PRIVATE_FILE)
    elif now - last >= interval and deps.fs.is_dir(join(project, s.string("paths.skills_dir"))):
        audit = s.string("curator.prompt_audit") == "remind"
        parts.append(deps.catalog.msg("notice.weekly_audit" if audit else "notice.weekly"))
    return parts


def build_notice(deps: Deps, project: str) -> str:
    now = deps.clock.now()
    parts = [p for p in [_changes(deps, project)] if p]
    waiting = queueing.pending_for(deps, project)
    if waiting:
        full = len(deps.queue.rows()) >= deps.settings.number("review.queue_max")
        parts.append(
            deps.catalog.msg("notice.queue_full" if full else "notice.queue", count=waiting)
        )
    for reason, count in sorted(queueing.stuck(deps).items()):
        parts.append(deps.catalog.msg(_STUCK.get(reason, "notice.stuck_limit"), count=count))
    held = [i for i in staging.pending(deps) if i["project"] == project]
    if held:
        parts.append(deps.catalog.msg("notice.staged", count=len(held)))
    parts += _weekly(deps, project, now)
    misled = flagged(deps, project)
    if misled:
        parts.append(deps.catalog.msg("notice.flagged", count=len(misled)))
    return " · ".join(parts)


def session_start(deps: Deps, payload: dict[str, Any]) -> dict[str, Any]:
    """The rule goes in on every start, because compaction drops it. The notice only on startup."""
    cli = join(deps.plugin_root, "bin", "navyk_cli.py")
    rule = deps.catalog.msg("rule.text", cli=f"python3 -I {cli}")
    project = queueing.project_of(deps, payload)
    housekeeping.run(deps)
    if payload.get("source", "startup") != "compact":
        probation.run_locked(deps, project)
    announce.mark_now(deps, project)
    known = skill_context.skills_line(deps, project)
    out: dict[str, Any] = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": f"{rule}\n{known}" if known else rule,
        }
    }
    shown: list[str] = []
    source = payload.get("source", "startup")
    if source == "startup":
        catchup.run(deps, project, str(payload.get("session_id") or ""))
        launcher.spawn_next(deps)
        notice = build_notice(deps, project)
        if notice:
            shown.append(deps.catalog.msg("notice.prefix", notice=notice))
    if source != "compact":
        # Only systemMessage reaches the person without entering the model's context.
        code = owner.issue(deps)
        if isinstance(code, Ok) and code.value:
            minutes = deps.settings.number("approval.code_minutes")
            shown.append(deps.catalog.msg("notice.owner_code", code=code.value, minutes=minutes))
    if shown:
        out["systemMessage"] = "\n".join(shown)
    return out
