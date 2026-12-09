# SPDX-License-Identifier: MIT
"""What `navyk doctor` says about stuck work, problems, damaged state and the logs folder."""

import json

from navyk.app import problems, queueing
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from navyk.core.paths import join
from navyk.core.problem import SKIPPED
from navyk.core.result import err

_REASONS = {
    "limit": "doctor.stuck_limit",
    "denied": "doctor.stuck_denied",
    "auth": "doctor.stuck_auth",
}


def _bad_lines(deps: Deps, path: str, *, queue: bool = False) -> int:
    if not deps.fs.is_file(path):
        return 0
    bad = 0
    for line in deps.fs.read_text(path).split("\n"):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        if not isinstance(row, dict) or (queue and QueueRow.from_json(row) is None):
            bad += 1
    return bad


def _bad_item(deps: Deps, path: str) -> int:
    """A staged item is one JSON object over several lines, not a row per line."""
    if not deps.fs.is_file(path):
        return 0
    try:
        item = json.loads(deps.fs.read_text(path))
    except json.JSONDecodeError:
        return 1
    return 0 if isinstance(item, dict) else 1


def damaged(deps: Deps) -> dict[str, int]:
    """Rows that cannot be read, by file. Each is skipped by the readers, never fatal."""
    p = deps.paths
    found = {
        deps.settings.string("files.queue"): _bad_lines(deps, p.queue, queue=True),
        deps.settings.string("files.reviewed"): _bad_lines(deps, p.reviewed),
        deps.settings.string("files.ledger"): _bad_lines(deps, p.ledger),
        deps.settings.string("files.staged"): sum(
            _bad_item(deps, join(p.staged, name, "item.json"))
            for name in deps.fs.list_dir(p.staged)
        ),
    }
    return {name: count for name, count in found.items() if count}


def record_damaged(deps: Deps) -> dict[str, int]:
    """Writes one problem row per damaged file, once, and returns the counts."""
    found = damaged(deps)
    for name, count in found.items():
        failure = err(ErrorCode.STATE_DAMAGED, file=name, count=count).failure
        problems.record(
            deps, "review", failure, subject=f"{name}:{count}", outcome=SKIPPED, once=True
        )
    return found


def _stuck_ids(deps: Deps) -> list[str]:
    return [r.session_id for r in deps.queue.rows() if queueing.exhausted(deps, r)]


def lines(deps: Deps) -> list[str]:
    msg = deps.catalog.msg
    out: list[str] = []
    for reason, count in sorted(queueing.stuck(deps).items()):
        out.append(msg(_REASONS.get(reason, "doctor.stuck_limit"), count=count))
    ids = _stuck_ids(deps)
    if ids:
        out.append(msg("doctor.given_up", count=len(ids), ids=", ".join(ids)))
    for name, count in record_damaged(deps).items():
        out.append(msg("doctor.damaged", file=name, count=count))
    recent = problems.recent(deps)
    out.append(
        msg("doctor.problems", count=len(recent), days=deps.settings.number("problems.recent_days"))
    )
    if recent:
        out.append(msg("doctor.log_next", days=deps.settings.number("problems.recent_days")))
    use = deps.logs.usage()
    out.append(msg("doctor.logs", used=use.bytes_used, budget=use.budget, files=use.files))
    return out
