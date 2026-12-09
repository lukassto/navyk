# SPDX-License-Identifier: MIT
"""One pass at a time: a lock file that a crashed run cannot hold forever."""

import hashlib
from datetime import datetime, timedelta

from navyk.app import problems
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.problem import SKIPPED
from navyk.core.result import Ok, Result, err
from navyk.ports.errors import PortError


def _is_stale(deps: Deps, modified: datetime) -> bool:
    stale = timedelta(seconds=deps.settings.number("review.lock_stale_seconds"))
    return deps.clock.now() - modified >= stale


def held(deps: Deps) -> bool:
    modified = deps.fs.modified(deps.paths.lock)
    return modified is not None and not _is_stale(deps, modified)


def _read(deps: Deps) -> str | None:
    try:
        return deps.fs.read_text(deps.paths.lock) if deps.fs.is_file(deps.paths.lock) else None
    except PortError:
        return None


def _take_over(deps: Deps, token: str) -> Result[str]:
    """Moves the stale file aside first. Of two starts that saw it, only one move can succeed.

    The loser of the move can have moved a fresh lock that the winner had just created. It sees
    that by the age of the moved file and puts the file back.
    """
    lock = deps.paths.lock
    unique = hashlib.sha256(f"{token}{deps.clock.now().isoformat()}".encode()).hexdigest()[:12]
    aside = f"{lock}.stale-{unique}"
    try:
        deps.fs.move(lock, aside)
    except PortError as error:
        # Either another start moved the file first, or the folder cannot be written.
        return (
            err(ErrorCode.IO_WRITE, path=lock, detail=error)
            if deps.fs.exists(lock)
            else err(ErrorCode.REVIEW_BUSY)
        )
    moved = deps.fs.modified(aside)
    if moved is not None and not _is_stale(deps, moved):
        deps.fs.create_exclusive(lock, deps.fs.read_text(aside))
        deps.fs.remove(aside)
        return err(ErrorCode.REVIEW_BUSY)
    deps.fs.remove(aside)
    return Ok(token) if deps.fs.create_exclusive(lock, token) else err(ErrorCode.REVIEW_BUSY)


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
        if deps.fs.create_exclusive(deps.paths.lock, token):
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
            deps.fs.write_text(deps.paths.lock, token)
        except PortError:
            return


def release(deps: Deps, token: str) -> None:
    """Removes the lock only when it is the one this pass took, never a successor's."""
    if _read(deps) == token:
        try:
            deps.fs.remove(deps.paths.lock)
        except PortError:
            return
