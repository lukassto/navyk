# SPDX-License-Identifier: MIT
"""Plain-text lines for what the writer decided."""

import json
from dataclasses import asdict

from navyk.app.pipeline import Outcome
from navyk.app.skills_view import Survey
from navyk.core.messages import Catalog
from navyk.core.models import QueueRow
from navyk.core.probation import PROBATION, PROVEN
from navyk.core.skillview import ACTIVE, AGENT_MADE, ARCHIVE_NEXT, REVIEW, STALE, SkillRow


def outcome_line(catalog: Catalog, outcome: Outcome) -> str:
    if outcome.failure is not None:
        return catalog.msg(
            "cli.rejected", label=outcome.label or "-", reason=catalog.describe(outcome.failure)
        )
    key = "cli.staged" if outcome.status == "staged" else "cli.applied"
    return catalog.msg(key, label=outcome.label, id=outcome.staged_id or outcome.ledger_id)


def queue_lines(catalog: Catalog, rows: list[QueueRow]) -> list[str]:
    """One line per queued session, oldest first, or the empty-queue line."""
    if not rows:
        return [catalog.msg("cli.queue_empty")]
    ordered = sorted(rows, key=lambda r: r.ended_at)
    return [
        catalog.msg("cli.queue_row", id=r.session_id, calls=r.tool_calls, title=r.title or "-")
        for r in ordered
    ]


_STATUS = {
    ACTIVE: "skills.status_active",
    STALE: "skills.status_stale",
    ARCHIVE_NEXT: "skills.status_archive",
    REVIEW: "skills.status_review",
}
_HELD = {
    "hand-written": "skills.held_hand_written",
    "pinned": "skills.held_pinned",
    "locked": "skills.held_locked",
    "auto-archive-off": "skills.held_auto_off",
    "new": "skills.held_new",
    "not-due": "skills.held_not_due",
}


def _signals(catalog: Catalog, row: SkillRow, window: int) -> str:
    """Last use, uses in the window and, for a patched skill, whether it was used again since."""
    msg = catalog.msg
    text = msg(
        "skills.signals",
        last=row.last_used or msg("skills.signals_never"),
        recent=row.recent_uses,
        window=window,
    )
    if row.patches:
        again = msg("skills.again_yes" if row.reused_after_patch else "skills.again_no")
        text += msg("skills.signals_patched", patches=row.patches, again=again)
    return text


def _probation(catalog: Catalog, row: SkillRow) -> str:
    """Where a skill stands in probation: on probation until a day, proven, or nothing."""
    if row.probation == PROVEN:
        return catalog.msg("skills.proven")
    if row.probation != PROBATION:
        return ""
    if row.probation_uses_left:
        return catalog.msg(
            "skills.probation_until_uses", until=row.probation_until, uses=row.probation_uses_left
        )
    return catalog.msg("skills.probation_until", until=row.probation_until)


_EVAL_KEYS = {
    "keep": "skills.eval_keep",
    "no-gain": "skills.eval_no_gain",
    "inconclusive": "skills.eval_inconclusive",
    "negative": "skills.eval_negative",
}


def _eval(catalog: Catalog, row: SkillRow) -> str:
    """What the eval found, for a result that says something. A missing result shows nothing."""
    key = _EVAL_KEYS.get(row.eval_verdict)
    return catalog.msg(key) if key else ""


def _row_line(catalog: Catalog, row: SkillRow, window: int) -> str:
    msg = catalog.msg
    flags = [
        msg(k) for k, on in (("skills.pinned", row.pinned), ("skills.locked", row.locked)) if on
    ]
    idle = (
        msg("skills.idle", days=row.days_idle, sessions=row.sessions_idle)
        if row.days_idle is not None
        else msg("skills.idle_unknown")
    )
    return (
        msg(
            "skills.row",
            name=row.name,
            origin=msg("skills.origin_agent" if row.origin == AGENT_MADE else "skills.origin_hand"),
            flags=msg("skills.flags", flags=", ".join(flags)) if flags else "",
            status=msg(_STATUS[row.status]),
            uses=row.uses,
            idle=idle,
            held=msg("skills.held", reason=msg(_HELD[row.held_by])) if row.held_by else "",
        )
        + _signals(catalog, row, window)
        + _probation(catalog, row)
        + _eval(catalog, row)
    )


def skills_text(catalog: Catalog, survey: Survey) -> str:
    """The listing as plain lines, then what an archive pass would do."""
    flagged = [
        *(catalog.msg("skills.damaged", name=n, reason=why) for n, why in survey.damaged),
        *([catalog.msg("skills.stuck", names=", ".join(survey.stuck))] if survey.stuck else []),
    ]
    if not survey.rows and not flagged:
        return catalog.msg("skills.none") + "\n"
    lines = [_row_line(catalog, row, survey.window_days) for row in survey.rows]
    lines.append(
        catalog.msg(
            "skills.summary",
            archive=len(survey.would_archive),
            stale=len(survey.would_report),
        )
    )
    if survey.would_review:
        lines.append(
            catalog.msg(
                "skills.summary_review",
                review=len(survey.would_review),
                names=", ".join(survey.would_review),
            )
        )
    if not survey.auto_archive:
        lines.append(catalog.msg("skills.summary_off"))
    lines.extend(flagged)
    return "\n".join(lines) + "\n"


def skills_json(survey: Survey, project: str) -> str:
    """The listing for scripts. Keys are stable, `pass` says what an archive pass would do."""
    document = {
        "project": project,
        "skills": [asdict(row) for row in survey.rows],
        "damaged": [{"name": n, "reason": why} for n, why in survey.damaged],
        "stuck": list(survey.stuck),
        "pass": {
            "auto_archive": survey.auto_archive,
            "archive": list(survey.would_archive),
            "review": list(survey.would_review),
            "report_stale": list(survey.would_report),
        },
    }
    return json.dumps(document, indent=2) + "\n"
