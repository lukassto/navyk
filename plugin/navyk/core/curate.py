# SPDX-License-Identifier: MIT
"""The deterministic curator pass: which agent-made skills are stale or archivable."""

from dataclasses import dataclass
from datetime import date

from navyk.core.models import SkillInfo

ORIGIN = "navyk"


@dataclass(frozen=True)
class CuratorRules:
    auto_archive: bool
    archive_after_sessions: int
    archive_after_days: int
    stale_after_days: int
    review_patches: int = 0  # 0 turns the review flag off


@dataclass(frozen=True)
class Action:
    kind: str  # "archive", "review" or "stale"
    skill: SkillInfo
    idle_days: int
    idle_sessions: int
    managed: bool


def managed(skill: SkillInfo) -> bool:
    """Only skills navyk made and nobody pinned or locked are ever changed automatically."""
    return skill.origin == ORIGIN and not skill.pinned and not skill.locked and not skill.flat


def _day(value: str) -> date | None:
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def last_activity(skill: SkillInfo) -> date | None:
    """The newer of last use and creation."""
    days = [d for d in (_day(skill.last_used), _day(skill.created)) if d]
    return max(days) if days else None


@dataclass(frozen=True)
class Idle:
    """How long a skill went unused: days since its last activity, and sessions started since."""

    days: int
    sessions: int


def idle_of(skill: SkillInfo, today: date, starts: list[str]) -> Idle | None:
    """None when the skill has neither a use nor a creation date to count from."""
    active = last_activity(skill)
    if active is None:
        return None
    return Idle((today - active).days, sum(1 for start in starts if start > active.isoformat()))


def archive_blocker(skill: SkillInfo, today: date, rules: CuratorRules, idle: Idle) -> str:
    """Why the archive pass keeps a skill: empty when it would archive it. One rule for all uses."""
    if skill.origin != ORIGIN:
        return "hand-written"
    if skill.pinned:
        return "pinned"
    if skill.locked:
        return "locked"
    if not rules.auto_archive:
        return "auto-archive-off"
    created = _day(skill.created) or last_activity(skill) or today
    if (today - created).days < rules.stale_after_days:
        return "new"
    due = idle.days >= rules.archive_after_days and idle.sessions >= rules.archive_after_sessions
    return "" if due else "not-due"


def needs_review(skill: SkillInfo, rules: CuratorRules) -> bool:
    """An agent-made skill patched often and not used again since its last patch."""
    return (
        managed(skill)
        and rules.review_patches > 0
        and skill.patches >= rules.review_patches
        and skill.reused_after_patch is False
    )


def decide(skill: SkillInfo, today: date, rules: CuratorRules, starts: list[str]) -> Action | None:
    """What the archive pass does with a skill: archive, flag, report as stale, or nothing."""
    idle = idle_of(skill, today, starts)
    if skill.flat or idle is None:
        return None
    if not archive_blocker(skill, today, rules, idle):
        return Action("archive", skill, idle.days, idle.sessions, managed(skill))
    if needs_review(skill, rules):
        return Action("review", skill, idle.days, idle.sessions, managed(skill))
    if idle.days >= rules.stale_after_days:
        return Action("stale", skill, idle.days, idle.sessions, managed(skill))
    return None


def plan(
    skills: list[SkillInfo], today: date, rules: CuratorRules, starts: list[str]
) -> list[Action]:
    """Archive needs both idle days and idle sessions, so a rarely opened project is not emptied."""
    decided = (decide(skill, today, rules, starts) for skill in skills)
    return [action for action in decided if action is not None]
