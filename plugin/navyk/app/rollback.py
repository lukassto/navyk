# SPDX-License-Identifier: MIT
"""Rollback: restore a change from its snapshot. The ledger and the archive are never touched."""

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.fingerprint import fingerprint
from navyk.core.modes import SHARED_DIR
from navyk.core.paths import join
from navyk.core.result import Ok, Result, err
from navyk.ports.errors import PortError
from navyk.ports.ledger import Entry

_ROLLBACKABLE = (
    "create",
    "patch",
    "write_file",
    "memory",
    "archive",
    "restore",
    "adopt",
    "unadopt",
)


def _find(deps: Deps, ledger_id: int) -> Entry | None:
    for entry in deps.ledger.entries():
        if entry.get("id") == ledger_id:
            return entry
    return None


def _free_target(deps: Deps, archive_root: str, path: str) -> str:
    """An archive path of today that is free, so a restored skill never lands on its old copy."""
    name = path.rstrip("/").rsplit("/", 1)[-1]
    target, suffix = join(archive_root, deps.today(), name), 1
    while deps.fs.exists(target):
        suffix += 1
        target = join(archive_root, deps.today(), f"{name}-{suffix}")
    return target


def _changed_since(deps: Deps, entry: Entry) -> list[str]:
    """Files the change wrote that no longer hold what it wrote. Old entries have no record."""
    written = entry.get("written")
    if not isinstance(written, dict):
        return []
    changed: list[str] = []
    for path, expected in written.items():
        text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
        if not isinstance(text, Ok) or fingerprint(text.value) != expected:
            changed.append(str(path))
    return sorted(changed)


def _restore(deps: Deps, entry: Entry, ledger_id: int) -> Result[None]:
    snapshot, root = str(entry.get("snapshot") or ""), str(entry["snapshot_root"])
    if not snapshot:
        return Ok(None)
    if not deps.snapshots.exists(snapshot):
        return err(ErrorCode.ROLLBACK_NO_SNAPSHOT, id=ledger_id)
    try:
        deps.snapshots.restore(snapshot, root)
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=root, detail=error)
    return Ok(None)


def _shelve(deps: Deps, entry: Entry) -> Result[list[str]]:
    """Moves what the change created into the archive, since there is nothing to restore."""
    shelved: list[str] = []
    for path in (str(p) for p in entry.get("created") or []):
        if deps.fs.exists(path):
            target = _free_target(deps, str(entry["archive_root"]), path)
            moved = fsresult.move(deps.fs, path, target, SHARED_DIR)
            if not isinstance(moved, Ok):
                return moved
            shelved.append(target)
    return Ok(shelved)


def rollback(deps: Deps, ledger_id: int, *, force: bool = False) -> Result[int]:
    """Undoes one ledger entry and records the rollback as a new entry.

    A file that was edited after the change would be overwritten by the snapshot, so the rollback
    refuses unless `force` is set.
    """
    entries = deps.ledger.entries()
    entry = _find(deps, ledger_id)
    if entry is None or entry.get("action") not in _ROLLBACKABLE:
        return err(ErrorCode.ROLLBACK_NOT_FOUND, id=ledger_id)
    if any(e.get("rollback_of") == ledger_id for e in entries):
        return err(ErrorCode.ROLLBACK_DONE, id=ledger_id)
    changed = [] if force else _changed_since(deps, entry)
    if changed:
        return err(ErrorCode.ROLLBACK_CHANGED, id=ledger_id, paths=", ".join(changed))
    snapshot = str(entry.get("snapshot") or "")
    restored = _restore(deps, entry, ledger_id)
    if not isinstance(restored, Ok):
        return restored
    shelved = _shelve(deps, entry)
    if not isinstance(shelved, Ok):
        return shelved
    done = deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "rollback",
            "rollback_of": ledger_id,
            "label": entry.get("label", ""),
            "project": entry.get("project", ""),
            "restored_from": snapshot,
            "shelved": shelved.value,
            "source": "owner",
        }
    )
    return Ok(done)
