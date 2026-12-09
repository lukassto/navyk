# SPDX-License-Identifier: MIT
"""Turns one record of navyk into a timeline event, or None when the record is unusable.

Only ids, names, counts and codes are taken over. A `note`, a message or a subject of a record
is never printed unless it is a short plain value, and a draft's text is never read at all.
"""

from collections.abc import Mapping
from typing import Any

from navyk.core.models import TAINTED, QueueRow
from navyk.core.timeline import (
    CHANGE,
    EVAL,
    PROBLEM,
    REQUEUE,
    REVIEW,
    ROLLBACK,
    STAGED,
    Event,
    count,
    moment,
    neutral,
    plain,
)

_CHANGES: Mapping[str, str] = {
    "create": "timeline.change_create",
    "patch": "timeline.change_patch",
    "write_file": "timeline.change_write_file",
    "memory": "timeline.change_memory",
    "archive": "timeline.change_archive",
}
_PROBATION: Mapping[str, str] = {
    "archive": "timeline.probation_archived",
    "probation_flag": "timeline.probation_flagged",
    "proven": "timeline.probation_proven",
}
_STAGED: Mapping[str, str] = {
    "pending": "timeline.staged_pending",
    "applied": "timeline.staged_applied",
    "rejected": "timeline.staged_rejected",
}
_AGAIN: Mapping[str, str] = {"requeue": "timeline.requeue", "retry": "timeline.retry"}
_WHEN = "%Y-%m-%d %H:%M"


def _text(row: Mapping[str, Any], name: str) -> str:
    return neutral(row.get(name, ""))


def _names(row: Mapping[str, Any], *keys: str) -> str:
    """Skill names of a curator row, neutralised. Only names, never free text."""
    names = [str(n) for key in keys if isinstance(row.get(key), list) for n in row[key]]
    return neutral(", ".join(names)) if names else "-"


def _listed(row: Mapping[str, Any], key: str) -> str:
    value = row.get(key)
    return str(len(value)) if isinstance(value, list) else "-"


def _curate(row: Mapping[str, Any]) -> tuple[str, str, dict[str, str]]:
    return (
        CHANGE,
        "timeline.curate",
        {
            "seen": count(row.get("seen")),
            "archived": _listed(row, "archived"),
            "merged": _listed(row, "merged"),
            "flagged": _listed(row, "review"),
            "kept": count(row.get("kept")),
            "names": _names(row, "archived", "merged"),
        },
    )


def _special(action: str, row: Mapping[str, Any], label: str) -> tuple[str, str, dict[str, str]]:
    """The kind, message key and parameters of an action that is not a plain skill change."""
    table: Mapping[str, tuple[str, str, dict[str, str]]] = {
        "curate": _curate(row) if action == "curate" else ("", "", {}),
        "reject": (CHANGE, "timeline.refused", {"label": label}),
        "rollback": (
            ROLLBACK,
            "timeline.rollback",
            {"id": count(row.get("rollback_of")), "label": label},
        ),
        "requeue": (REQUEUE, "timeline.requeue", {}),
        "retry": (REQUEUE, "timeline.retry", {}),
        "eval": (EVAL, "timeline.eval", {"label": label, "verdict": plain(row.get("verdict", ""))}),
        "stage": (
            STAGED,
            "timeline.staged_ledger",
            {"label": label, "id": plain(row.get("staged"))},
        ),
    }
    return table.get(action) or (
        CHANGE,
        "timeline.change_other",
        {"action": action, "label": label},
    )


def from_ledger(row: Mapping[str, Any]) -> Event | None:
    at = moment(row.get("at"))
    if at is None:
        return None
    action, label, session = (
        _text(row, "action") or "-",
        _text(row, "label") or "-",
        _text(row, "session"),
    )
    code = plain(row["code"]) if row.get("code") else ""
    if row.get("source") == "probation" and action in _PROBATION:
        reasons = ", ".join(plain(r) for r in row.get("reasons") or [] if isinstance(r, str))
        params = {"label": label, "reasons": reasons or "-"}
        return Event(at, CHANGE, _PROBATION[action], params, session, code)
    if action in _CHANGES:
        tainted = row.get("provenance") == TAINTED
        note = ("timeline.tainted", {"id": count(row.get("id"))}) if tainted else ("", {})
        return Event(at, CHANGE, _CHANGES[action], {"label": label}, session, code, *note)
    kind, key, params = _special(action, row, label)
    session = session or (label if kind == REQUEUE else "")
    return Event(at, kind, key, params, session, code)


def from_reviewed(row: Mapping[str, Any]) -> Event | None:
    """One reviewed session. Keys that other versions add, such as statistics, are ignored."""
    at = moment(row.get("reviewed_at"))
    session = row.get("session_id")
    if at is None or not isinstance(session, str):
        return None
    sources = row.get("untrusted_sources")
    local = row.get("local_sources")
    params = {
        "local": str(len(local)) if isinstance(local, list) else "0",
        "calls": count(row.get("tool_calls")),
        "attempts": count(row.get("attempts")),
        "note": plain(row.get("note", "")),
        "untrusted": str(len(sources)) if isinstance(sources, list) else "0",
    }
    return Event(at, REVIEW, "timeline.reviewed", params, neutral(session))


def from_problem(row: Mapping[str, Any]) -> Event | None:
    at = moment(row.get("at"))
    if at is None or "code" not in row:
        return None
    params = {
        "stage": plain(row.get("stage", "")),
        "outcome": plain(row.get("outcome", "")),
        "attempt": count(row.get("attempt")),
    }
    return Event(at, PROBLEM, "timeline.problem", params, _text(row, "session"), plain(row["code"]))


def from_staged(meta: Mapping[str, Any]) -> Event | None:
    status = str(meta.get("status"))
    if status not in _STAGED:
        return None
    at = moment(meta.get("staged_at" if status == "pending" else "closed_at"))
    provenance = meta.get("provenance")
    session = provenance.get("session", "") if isinstance(provenance, dict) else ""
    if at is None:
        return None
    params = {
        "id": plain(meta.get("id", "")),
        "kind": plain(meta.get("kind", "")),
        "label": _text(meta, "label") or "-",
    }
    return Event(at, STAGED, _STAGED[status], params, neutral(session))


def from_queue(row: QueueRow) -> Event | None:
    """A session that still waits, and why: a limit or a denial postpones it to a later time."""
    at = moment(row.ended_at or row.started_at)
    if at is None:
        return None
    reason = row.defer_reason
    params = {
        "calls": str(row.tool_calls),
        "done": str(row.reviewed_tool_calls),
        "attempts": str(row.attempts),
        "reason": plain(reason),
    }
    session = neutral(row.session_id)
    if not reason:
        return Event(at, REVIEW, "timeline.queue_waiting", params, session)
    later = moment(row.retry_after)
    params["until"] = later.strftime(_WHEN) if later else "-"
    return Event(at, REVIEW, "timeline.queue_deferred", params, session)
