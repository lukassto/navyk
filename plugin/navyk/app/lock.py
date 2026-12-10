# SPDX-License-Identifier: MIT
"""One pass at a time: a lock file that a crashed run cannot hold forever."""

import hashlib
from datetime import datetime, timedelta

from navyk.app import problems
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.modes import PRIVATE_DIR, PRIVATE_FILE
from navyk.core.problem import SKIPPED
from navyk.core.result import Ok, Result, err
from navyk.ports.errors import PortError


def _read_at(deps: Deps, path: str) -> str | None:
    try:
        return deps.fs.read_text(path) if deps.fs.is_file(path) else None
    except PortError:
        return None


def _is_stale(deps: Deps, path: str, modified: datetime) -> bool:
    """Whether the lock file at `path` is old enough to be ignored.

    A lock with an owner is stale after `lock_stale_seconds`. One that is empty or unreadable has
    no running pass behind it for long: a writer needs a moment between create and write, so only
    a short wait is respected.
    """
    named = bool((_read_at(deps, path) or "").strip())
    key = "review.lock_stale_seconds" if named else "review.lock_empty_seconds"
    return deps.clock.now() - modified >= timedelta(seconds=deps.settings.number(key))


def held(deps: Deps) -> bool:
    modified = deps.fs.modified(deps.paths.lock)
    return modified is not None and not _is_stale(deps, deps.paths.lock, modified)


def _read(deps: Deps) -> str | None:
    return _read_at(deps, deps.paths.lock)


def _take_over(deps: Deps, token: str) -> Result[str]:
    """Moves the stale file aside first. Of two starts that saw it, only one move can succeed.

    The loser of the move can have moved a fresh lock that the winner had just created. It sees
    that by the age of the moved file and puts the file back.
    """
    lock = deps.paths.lock
    unique = hashlib.sha256(f"{token}{deps.clock.now().isoformat()}".encode()).hexdigest()[:12]
    aside = f"{lock}.stale-{unique}"
    try:
        deps.fs.move(lock, aside, PRIVATE_DIR)
    except PortError as error:
        # Either another start moved the file first, or the folder cannot be written.
        return (
            err(ErrorCode.IO_WRITE, path=lock, detail=error)
            if deps.fs.exists(lock)
            else err(ErrorCode.REVIEW_BUSY)
        )
    moved = deps.fs.modified(aside)
    if moved is not None and not _is_stale(deps, aside, moved):
        deps.fs.create_exclusive(lock, deps.fs.read_text(aside), PRIVATE_FILE)
        deps.fs.remove(aside)
        return err(ErrorCode.REVIEW_BUSY)
    deps.fs.remove(aside)
    return (
        Ok(token)
        if deps.fs.create_exclusive(lock, token, PRIVATE_FILE)
        else err(ErrorCode.REVIEW_BUSY)
    )


def _take_over_noted(deps: Deps, token: str) -> Result[str]:
    taken = _take_over(deps, token)
    if isinstance(taken, Ok):
        problems.record(deps, "review", ErrorCode.REVIEW_LOCK_STALE, outcome=SKIPPED)
    return taken


def acquire(deps: Deps, label: str) -> Result[str]:
    """Takes the lock by creating its file in one step. Returns the token that proves ownership.

    A lock older than the stale limit is taken over, see `_take_over`. Keep the token: only the
    holder of it may refresh or release the lock.
    """
    token = f"{label} {deps.now_iso()}\n"
    try:
        if deps.fs.create_exclusive(deps.paths.lock, token, PRIVATE_FILE):
            return Ok(token)
        if held(deps):
            return err(ErrorCode.REVIEW_BUSY)
        return _take_over_noted(deps, token)
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=deps.paths.lock, detail=error)


def refresh(deps: Deps, token: str) -> None:
    """Renews the age of the lock before a long step, but only while it is still ours."""
    if _read(deps) == token:
        try:
            deps.fs.write_text(deps.paths.lock, token, PRIVATE_FILE)
        except PortError:
            return


def release(deps: Deps, token: str) -> None:
    """Removes the lock only when it is the one this pass took, never a successor's."""
    if _read(deps) == token:
        try:
            deps.fs.remove(deps.paths.lock)
        except PortError:
            return
