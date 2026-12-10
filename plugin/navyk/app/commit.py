# SPDX-License-Identifier: MIT
"""The only code path that changes skills and memory: snapshot, write, ledger."""

from dataclasses import dataclass

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.fingerprint import fingerprint
from navyk.core.models import Provenance
from navyk.core.modes import SHARED_DIR, SHARED_FILE
from navyk.core.plan import Plan
from navyk.core.result import Err, Ok, Result, err
from navyk.ports.errors import PortError


@dataclass(frozen=True)
class CommitMeta:
    project: str
    prov: Provenance
    evidence: tuple[str, ...] = ()
    staged: str = ""
    approved_by: str = ""
    reasons: tuple[str, ...] = ()  # reason codes of an automatic archive, shown by `navyk log`


def _apply(deps: Deps, plan: Plan) -> Err | None:
    for write in plan.writes:
        done = fsresult.write(deps.fs, write.path, write.text, SHARED_FILE)
        if not isinstance(done, Ok):
            return done
    for source, target in plan.moves:
        done = fsresult.move(deps.fs, source, target, SHARED_DIR)
        if not isinstance(done, Ok):
            return done
    return None


def commit(deps: Deps, plan: Plan, meta: CommitMeta) -> Result[int]:
    """Snapshots first, applies the plan, then records it. A failed write restores the snapshot."""
    ledger_id = deps.ledger.next_id()
    snapshot = ""
    try:
        if plan.snapshot_rels:
            snapshot = deps.snapshots.create(f"{ledger_id:06d}", plan.root, plan.snapshot_rels)
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=plan.root, detail=error)
    failure = _apply(deps, plan)
    if failure:
        if snapshot:
            try:
                deps.snapshots.restore(snapshot, plan.root)
            except PortError:
                return failure
        return failure
    entry = {
        "at": deps.now_iso(),
        "action": plan.action,
        "label": plan.label,
        "target": plan.target,
        "project": meta.project,
        "provenance": meta.prov.taint,
        "session": meta.prov.session,
        "source": meta.prov.source,
        "snapshot": snapshot,
        "snapshot_root": plan.root,
        "archive_root": plan.archive_root,
        "created": list(plan.created),
        "moved": [list(pair) for pair in plan.moves],
        "written": {write.path: fingerprint(write.text) for write in plan.writes},
        "warnings": list(plan.warnings),
        "eval_pending": plan.eval_pending,
        "evidence": list(meta.evidence),
        "staged": meta.staged,
        "approved_by": meta.approved_by,
        "reasons": list(meta.reasons),
    }
    try:
        written = deps.ledger.append(entry)
        deps.snapshots.prune(deps.settings.number("snapshots.keep"))
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=deps.paths.ledger, detail=error)
    return Ok(written)
