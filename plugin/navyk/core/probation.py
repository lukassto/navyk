# SPDX-License-Identifier: MIT
"""Probation of new agent-made skills: how closely one is watched and when it is archived.

Pure rules. A new skill is active at once and on probation for a number of days and uses,
whichever comes later. Findings are deterministic and model-free. Hand-written, pinned and locked
skills are never judged. After probation without findings a skill is proven, and then only an
error-level re-scan can archive it. The signals are proxies that can be wrong, see the how-to.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from navyk.core.curate import managed
from navyk.core.messages import Catalog
from navyk.core.models import TAINTED, SkillInfo

PROBATION = "probation"
PROVEN = "proven"
REGULAR = "regular"  # probation is over but the skill had findings, so it is not proven
NONE = ""  # hand-written, pinned or locked: not judged

ARCHIVE = "archive"
PROVE = "prove"
KEEP = "keep"

VOTES = "votes"
EVAL = "eval"
CORRECTION = "correction"
ERRORS = "errors"

REASON_KEYS = {
    "scan-hidden": "probation.reason_hidden",
    "scan-injection": "probation.reason_injection",
    "scan-secret": "probation.reason_secret",
    "scan-lint": "probation.reason_lint",
    "scan-risky": "probation.reason_risky",
    VOTES: "probation.reason_votes",
    EVAL: "probation.reason_eval",
    CORRECTION: "probation.reason_correction",
    ERRORS: "probation.reason_errors",
}


@dataclass(frozen=True)
class ProbationRules:
    enabled: bool = True
    auto_archive: bool = True
    days: int = 7
    uses: int = 3
    tainted_days: int = 21
    tainted_uses: int = 6
    votes_sessions: int = 2
    correction_sessions: int = 3
    error_sessions: int = 3
    harm_points: int = 2
    tainted_harm_points: int = 1
    tainted_discount: int = 1
    settled_votes_sessions: int = 3
    settled_correction_sessions: int = 5
    settled_error_sessions: int = 5
    settled_harm_points: int = 3


@dataclass(frozen=True)
class Signals:
    scan: tuple[str, ...] = ()  # reason codes of error-level findings of the re-scan
    vote_sessions: int = 0  # distinct sessions with a harmful vote that came with evidence
    eval_negative: bool = False
    correction_sessions: int = 0
    error_sessions: int = 0


@dataclass(frozen=True)
class Standing:
    state: str
    until: str = ""  # the day probation ends at the earliest
    uses_left: int = 0  # uses still needed


@dataclass(frozen=True)
class Verdict:
    action: str  # ARCHIVE, PROVE or KEEP
    reasons: tuple[str, ...] = ()


def _day(value: str) -> date | None:
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def standing(skill: SkillInfo, rules: ProbationRules, today: date, *, proven: bool) -> Standing:
    """Whether a skill is on probation, proven, or past probation without being proven."""
    if not managed(skill):
        return Standing(NONE)
    if proven:
        return Standing(PROVEN)
    tainted = skill.provenance == TAINTED
    days, uses = (rules.tainted_days, rules.tainted_uses) if tainted else (rules.days, rules.uses)
    end = (_day(skill.created) or today) + timedelta(days=days)
    left = max(uses - skill.uses, 0)
    if today >= end and not left:
        return Standing(REGULAR, end.isoformat())
    return Standing(PROBATION, end.isoformat(), left)


def _thresholds(rules: ProbationRules, state: str, *, tainted: bool) -> tuple[int, int, int, int]:
    """Sessions needed for votes, corrections and errors, and the points that archive."""
    if state == PROBATION:
        sessions = (rules.votes_sessions, rules.correction_sessions, rules.error_sessions)
        points = rules.tainted_harm_points if tainted else rules.harm_points
    else:
        sessions = (
            rules.settled_votes_sessions,
            rules.settled_correction_sessions,
            rules.settled_error_sessions,
        )
        points = rules.settled_harm_points
    discount = rules.tainted_discount if tainted else 0
    votes, corrections, errors = (max(1, n - discount) for n in sessions)
    return votes, corrections, errors, points


def active_signals(
    signals: Signals, rules: ProbationRules, state: str, *, tainted: bool
) -> tuple[str, ...]:
    """The signals that reach their threshold. Each counts once, a negative eval counts at once."""
    votes, corrections, errors, _ = _thresholds(rules, state, tainted=tainted)
    wanted = (
        (VOTES, signals.vote_sessions >= votes),
        (EVAL, signals.eval_negative),
        (CORRECTION, signals.correction_sessions >= corrections),
        (ERRORS, signals.error_sessions >= errors),
    )
    return tuple(name for name, on in wanted if on)


def decide(skill: SkillInfo, rules: ProbationRules, now: Standing, signals: Signals) -> Verdict:
    """Archive on an error-level re-scan, or on enough signals. Prove a clean skill after probation.

    A proven skill is judged by the re-scan alone. A skill that is not judged (`standing` says
    NONE for hand-written, pinned and locked ones) always gets KEEP.
    """
    if now.state == NONE or not rules.enabled:
        return Verdict(KEEP)
    tainted = skill.provenance == TAINTED
    if signals.scan:
        return Verdict(ARCHIVE, signals.scan)
    if now.state == PROVEN:
        return Verdict(KEEP)
    active = active_signals(signals, rules, now.state, tainted=tainted)
    if len(active) >= _thresholds(rules, now.state, tainted=tainted)[3]:
        return Verdict(ARCHIVE, active)
    if now.state == REGULAR and not active:
        return Verdict(PROVE)
    return Verdict(KEEP, active)


def reasons_text(catalog: Catalog, codes: tuple[str, ...]) -> str:
    return ", ".join(catalog.msg(REASON_KEYS[c]) for c in codes if c in REASON_KEYS)
