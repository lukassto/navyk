# SPDX-License-Identifier: MIT
"""Staged approval: proposals wait with a diff until the owner applies them."""

import hashlib
import json
import re
from typing import Any

from navyk.app import fsresult
from navyk.app.baseline import before_text
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.planning import prepare
from navyk.core.codes import ErrorCode
from navyk.core.judge import after_write
from navyk.core.models import Proposal, Provenance
from navyk.core.modes import PRIVATE_DIR, PRIVATE_FILE
from navyk.core.paths import join
from navyk.core.plan import Plan, render_diff
from navyk.core.proposals import parse_proposal, to_json
from navyk.core.result import Err, Ok, Result, err
from navyk.core.scan import ScanReport, introduced, merge, scan_text

PENDING = "pending"
REJECTED = "rejected"
APPLIED = "applied"
_META = "item.json"
_CLAIMED = "item.json.claimed"
_ID = re.compile(rf"[0-9a-f]{{{8}}}")
_REQUIRED = ("id", "project", "label", "kind", "reasons", "provenance", "proposal")
_DIFF = "diff.patch"
_ID_LENGTH = 8
_NO_LIMIT = 10**9
_CASES_MAX = 3


def _status_of(deps: Deps, item_id: str) -> str | None:
    """The status an item on disk carries, or None when there is none or it cannot be read."""
    path = join(deps.paths.staged, item_id, _META)
    text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
    if not isinstance(text, Ok):
        return None
    try:
        meta = json.loads(text.value)
    except json.JSONDecodeError:
        return None
    return str(meta.get("status")) if isinstance(meta, dict) else None


def stage(
    deps: Deps, p: Proposal, plan: Plan, project: str, prov: Provenance, reasons: tuple[str, ...]
) -> Result[str]:
    """Stores a proposal and its diff. The id hashes the content, so staging twice is one item."""
    body = to_json(p)
    key = json.dumps([project, body], sort_keys=True)
    item_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:_ID_LENGTH]
    folder = join(deps.paths.staged, item_id)
    closed = _status_of(deps, item_id)
    if closed == REJECTED:
        return err(ErrorCode.STAGE_REJECTED, id=item_id)
    if closed is not None and closed != PENDING:
        return err(ErrorCode.STAGE_CLOSED, id=item_id, status=closed)
    meta = {
        "id": item_id,
        "status": PENDING,
        "project": project,
        "label": plan.label,
        "kind": p.kind,
        "reasons": list(reasons),
        "provenance": {"taint": prov.taint, "session": prov.session, "source": prov.source},
        "staged_at": deps.now_iso(),
        "proposal": body,
    }
    for name, text in ((_META, json.dumps(meta, indent=1)), (_DIFF, render_diff(plan))):
        done = fsresult.write(deps.fs, join(folder, name), text, PRIVATE_FILE)
        if not isinstance(done, Ok):
            return done
    return Ok(item_id)


def _wellformed(meta: object) -> bool:
    """Whether a parsed item has every field the other functions read."""
    return (
        isinstance(meta, dict)
        and all(key in meta for key in _REQUIRED)
        and isinstance(meta["reasons"], list)
        and isinstance(meta["provenance"], dict)
        and all(key in meta["provenance"] for key in ("taint", "session", "source"))
        and isinstance(meta["proposal"], dict)
        and isinstance(meta["proposal"].get("evidence"), list)
    )


def _load(deps: Deps, item_id: str) -> Result[dict[str, Any]]:
    """A pending item. A missing, closed, damaged or foreign file is simply not found."""
    path = join(deps.paths.staged, item_id, _META)
    if not _ID.fullmatch(item_id) or not deps.fs.is_file(path):
        return err(ErrorCode.STAGE_NOT_FOUND, id=item_id)
    text = fsresult.read(deps.fs, path)
    if not isinstance(text, Ok):
        return text
    try:
        meta = json.loads(text.value)
    except json.JSONDecodeError:
        return err(ErrorCode.STAGE_NOT_FOUND, id=item_id)
    if _wellformed(meta) and meta.get("status") == PENDING:
        return Ok(meta)
    return err(ErrorCode.STAGE_NOT_FOUND, id=item_id)


def pending(deps: Deps) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for name in deps.fs.list_dir(deps.paths.staged):
        loaded = _load(deps, name)
        if isinstance(loaded, Ok):
            items.append(loaded.value)
    return items


def show(deps: Deps, item_id: str) -> Result[str]:
    meta = _load(deps, item_id)
    if not isinstance(meta, Ok):
        return meta
    diff = fsresult.read(deps.fs, join(deps.paths.staged, item_id, _DIFF))
    if not isinstance(diff, Ok):
        return diff
    head = deps.catalog.msg(
        "staged.header",
        id=item_id,
        kind=meta.value["kind"],
        label=meta.value["label"],
        reasons=", ".join(meta.value["reasons"]),
        taint=meta.value["provenance"]["taint"],
    )
    return Ok(f"{head}\n{diff.value}")


def _close(
    deps: Deps, item_id: str, meta: dict[str, Any], status: str, ledger_id: int
) -> Result[None]:
    meta = {**meta, "status": status, "closed_at": deps.now_iso(), "ledger_id": ledger_id}
    return fsresult.write(
        deps.fs, join(deps.paths.staged, item_id, _META), json.dumps(meta, indent=1), PRIVATE_FILE
    )


def _hidden(deps: Deps, project: str, p: Proposal, prov: Provenance) -> ScanReport:
    """Hidden characters of the change.

    Those already in the file the change starts from do not count, unless the session is tainted.
    """
    texts = [*p.written_text(), p.skill, p.file, p.old]
    before = None if prov.tainted else before_text(deps, project, p)
    after = None if before is None else after_write(p, before)
    if before is None or after is None:
        return scan_text(texts, ())
    rest = scan_text([p.skill, p.file], ())
    return merge(rest, introduced(before, after, ()))


def approve(deps: Deps, item_id: str) -> Result[int]:
    """Applies a staged proposal. Hidden characters and state drift are checked again, now."""
    loaded = _load(deps, item_id)
    if not isinstance(loaded, Ok):
        return loaded
    meta = loaded.value
    claimed = _claim(deps, item_id)
    if not isinstance(claimed, Ok):
        return claimed
    done = _apply(deps, item_id, meta)
    if isinstance(done, Ok):
        _close(deps, item_id, meta, APPLIED, done.value)
        deps.fs.remove(join(deps.paths.staged, item_id, _CLAIMED))
    else:
        fsresult.move(
            deps.fs,
            join(deps.paths.staged, item_id, _CLAIMED),
            join(deps.paths.staged, item_id, _META),
            PRIVATE_DIR,
        )
    return done


def _claim(deps: Deps, item_id: str) -> Result[None]:
    """Renames the item file. Only one of two simultaneous approvals can: the other finds none."""
    folder = join(deps.paths.staged, item_id)
    moved = fsresult.move(deps.fs, join(folder, _META), join(folder, _CLAIMED), PRIVATE_DIR)
    return Ok(None) if isinstance(moved, Ok) else err(ErrorCode.STAGE_NOT_FOUND, id=item_id)


def _apply(deps: Deps, item_id: str, meta: dict[str, Any]) -> Result[int]:
    parsed = parse_proposal(meta["proposal"], _NO_LIMIT, _CASES_MAX)
    if not isinstance(parsed, Ok):
        return parsed
    p = parsed.value
    prov = Provenance(**meta["provenance"])
    report = _hidden(deps, meta["project"], p, prov)
    if report.hidden:
        return err(ErrorCode.SCAN_HIDDEN_CHARS, chars=", ".join(report.hidden))
    planned = prepare(deps, meta["project"], p, prov)
    if isinstance(planned, Err):
        return err(ErrorCode.STAGE_STALE, id=item_id, reason=deps.catalog.describe(planned.failure))
    return commit(
        deps,
        planned.value,
        CommitMeta(
            meta["project"],
            prov,
            tuple(e["text"] for e in meta["proposal"]["evidence"]),
            item_id,
            "owner",
        ),
    )


def reject(deps: Deps, item_id: str) -> Result[None]:
    loaded = _load(deps, item_id)
    if not isinstance(loaded, Ok):
        return loaded
    return _close(deps, item_id, loaded.value, REJECTED, 0)
