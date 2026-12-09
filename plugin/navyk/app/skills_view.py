# SPDX-License-Identifier: MIT
"""The read-only listing of a project's skills. It shares its rules and data with the curator."""

from dataclasses import dataclass

from navyk.app import skill_health
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills, with_usage
from navyk.app.rulesets import curator_rules
from navyk.core.skillview import ARCHIVE_NEXT, REVIEW, STALE, SkillRow, row_of


@dataclass(frozen=True)
class Survey:
    rows: tuple[SkillRow, ...]
    auto_archive: bool
    damaged: tuple[tuple[str, str], ...] = ()  # (skill, reason)
    stuck: tuple[str, ...] = ()  # skills with a proposal that waits too long
    window_days: int = 0  # `curator.usage_window_days`, for the use signal

    @property
    def would_archive(self) -> tuple[str, ...]:
        return tuple(r.name for r in self.rows if r.status == ARCHIVE_NEXT)

    @property
    def would_review(self) -> tuple[str, ...]:
        return tuple(r.name for r in self.rows if r.status == REVIEW)

    @property
    def would_report(self) -> tuple[str, ...]:
        return tuple(r.name for r in self.rows if r.status == STALE)


def survey(deps: Deps, project: str) -> Survey:
    """Every skill with its status. Writes nothing."""
    skills, starts = with_usage(deps, project, list_skills(deps, project))
    rules = curator_rules(deps.settings)
    today = deps.clock.now().date()
    rows = [row_of(s, today, rules, starts) for s in skills if not s.flat]
    return Survey(
        tuple(sorted(rows, key=lambda r: r.name)),
        rules.auto_archive,
        skill_health.damaged(deps, project),
        skill_health.stuck(deps, project),
        deps.settings.number("curator.usage_window_days"),
    )
