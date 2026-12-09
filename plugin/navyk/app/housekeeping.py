# SPDX-License-Identifier: MIT
"""Keeps the state folder bounded: logs, leftover digests and closed staged proposals.

Only scratch and history copies are removed. Skills, the archive, the ledger and snapshots are
never touched here: the ledger is append-only and snapshots have their own `snapshots.keep`.
"""

import json
from datetime import timedelta

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core.paths import join
from navyk.core.result import Ok


def _stale_digests(deps: Deps) -> list[str]:
    queued = {r.session_id for r in deps.queue.rows()}
    cutoff = deps.clock.now() - timedelta(days=deps.settings.number("state.digest_max_age_days"))
    found: list[str] = []
    for name in deps.fs.list_dir(deps.paths.digests):
        path = join(deps.paths.digests, name)
        stamp = deps.fs.modified(path)
        if name.removesuffix(".md") not in queued and stamp is not None and stamp < cutoff:
            found.append(path)
    return found


def _closed_staged(deps: Deps) -> list[tuple[str, str]]:
    """(closed_at, folder) of every staged item that is not pending any more."""
    closed: list[tuple[str, str]] = []
    for name in deps.fs.list_dir(deps.paths.staged):
        folder = join(deps.paths.staged, name)
        text = fsresult.read(deps.fs, join(folder, "item.json"))
        try:
            meta = json.loads(text.value) if isinstance(text, Ok) else {}
        except json.JSONDecodeError:
            continue
        if isinstance(meta, dict) and meta.get("status") not in (None, "pending"):
            closed.append((str(meta.get("closed_at", "")), folder))
    return sorted(closed)


def run(deps: Deps) -> int:
    """Prunes the logs, drops old leftover digests and the oldest closed proposals."""
    removed = deps.logs.prune()
    for path in _stale_digests(deps):
        deps.fs.remove(path)
        removed += 1
    keep = deps.settings.number("state.closed_staged_keep")
    closed = _closed_staged(deps)
    for _, folder in closed[: max(0, len(closed) - keep)]:
        deps.fs.remove_tree(folder)
        removed += 1
    return removed
