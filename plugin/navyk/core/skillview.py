# SPDX-License-Identifier: MIT
"""One skill as the owner sees it: origin, use, idleness and what the archive pass does."""

from dataclasses import dataclass
from datetime import date

from navyk.core.curate import ORIGIN, CuratorRules, archive_blocker, decide, idle_of
from navyk.core.models import SkillInfo

ACTIVE = "active"
STALE = "stale"
ARCHIVE_NEXT = "archive-next"
AGENT_MADE = "agent-made"
HAND_WRITTEN = "hand-written"


@dataclass(frozen=True)
class SkillRow:
    name: str
    origin: str
    provenance: str
    pinned: bool
    locked: bool
    uses: int
    last_used: str  # empty when never used
    days_idle: int | None  # None without a use or creation date
    sessions_idle: int | None
    status: str
    held_by: str  # why the archive pass keeps a stale skill, empty otherwise


def row_of(skill: SkillInfo, today: date, rules: CuratorRules, starts: list[str]) -> SkillRow:
    """Uses the same decision as the archive pass, so the listing cannot disagree with it."""
    idle = idle_of(skill, today, starts)
    action = decide(skill, today, rules, starts)
    status = ACTIVE if action is None else ARCHIVE_NEXT if action.kind == "archive" else STALE
    held = archive_blocker(skill, today, rules, idle) if idle and status == STALE else ""
    return SkillRow(
        name=skill.name,
        origin=AGENT_MADE if skill.origin == ORIGIN else HAND_WRITTEN,
        provenance=skill.provenance,
        pinned=skill.pinned,
        locked=skill.locked,
        uses=skill.uses,
        last_used=skill.last_used,
        days_idle=idle.days if idle else None,
        sessions_idle=idle.sessions if idle else None,
        status=status,
        held_by=held,
    )
