# SPDX-License-Identifier: MIT
"""Review without SessionEnd: queue earlier sessions of the project that ended without a hook.

A killed terminal or a window that stays open never fires SessionEnd, so such a session would
never be learned from. At a start, and at a Stop checkpoint, the finished-looking transcripts of
the same project that nobody queued or reviewed are queued, a few per start.
"""

import json
from datetime import datetime, timedelta

from navyk.app import fsresult, queueing
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join, slug
from navyk.core.result import Ok

# Skips that mean "this transcript is not worth reading again until it changes".
_FINAL = (ErrorCode.QUEUE_SHORT, ErrorCode.QUEUE_REVIEW_SESSION, ErrorCode.QUEUE_SEEN)
_SUFFIX = ".jsonl"


def _stamp_file(deps: Deps, project: str) -> str:
    return join(deps.paths.curated, f"catchup-{slug(project)}")


def _checked(deps: Deps, path: str) -> dict[str, str]:
    text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
    try:
        data = json.loads(text.value) if isinstance(text, Ok) else {}
    except json.JSONDecodeError:
        data = {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _known(deps: Deps) -> set[str]:
    return {r.session_id for r in deps.queue.rows()} | {
        str(r.get("session_id")) for r in deps.queue.reviewed()
    }


def _candidates(deps: Deps, project: str, current: str) -> list[tuple[datetime, str, str]]:
    s = deps.settings
    now = deps.clock.now()
    settled = now - timedelta(seconds=s.number("review.catchup_settle_seconds"))
    oldest = now - timedelta(days=s.number("review.catchup_days"))
    folder = join(deps.paths.projects, slug(project))
    found: list[tuple[datetime, str, str]] = []
    for name in deps.fs.list_dir(folder):
        path = join(folder, name)
        stamp = deps.fs.modified(path) if name.endswith(_SUFFIX) else None
        session = name.removesuffix(_SUFFIX)
        if stamp is not None and oldest <= stamp <= settled and session != current:
            found.append((stamp, session, path))
    found.sort(reverse=True)
    return found[: s.number("review.catchup_scan_max")]


def run(deps: Deps, project: str, current: str) -> int:
    """Queues up to `review.catchup_max` earlier sessions. Returns how many were queued."""
    s = deps.settings
    if not s.flag("review.enabled") or deps.fs.exists(deps.paths.off_switch):
        return 0
    stamp_path = _stamp_file(deps, project)
    checked = _checked(deps, stamp_path)
    known = _known(deps)
    deadline = deps.clock.now() + timedelta(seconds=s.number("review.catchup_seconds"))
    queued = 0
    for stamp, session, path in _candidates(deps, project, current):
        if queued >= s.number("review.catchup_max") or deps.clock.now() >= deadline:
            break
        if session in known or checked.get(session) == stamp.isoformat():
            continue
        result = queueing.enqueue(
            deps, {"session_id": session, "transcript_path": path, "cwd": project}
        )
        if isinstance(result, Ok):
            queued += 1
        elif result.failure.code in _FINAL:
            checked[session] = stamp.isoformat()
        elif result.failure.code is ErrorCode.QUEUE_FULL:
            break
    fsresult.write(deps.fs, stamp_path, json.dumps(checked), PRIVATE_FILE)
    return queued
