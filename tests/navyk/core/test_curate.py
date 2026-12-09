# SPDX-License-Identifier: MIT
from datetime import date

from navyk.core.curate import CuratorRules, last_activity, managed, plan
from navyk.core.models import SkillInfo

RULES = CuratorRules(
    auto_archive=True, archive_after_sessions=30, archive_after_days=30, stale_after_days=14
)
TODAY = date(2026, 12, 8)
STARTS = [f"2026-11-{d:02d}" for d in range(1, 31)] * 2  # 60 sessions after the skill's last use


def skill(**kw: object) -> SkillInfo:
    base: dict[str, object] = {
        "name": "s",
        "path": "/p",
        "origin": "navyk",
        "created": "2026-01-01",
        "last_used": "2026-01-02",
    }
    return SkillInfo(**{**base, **kw})  # type: ignore[arg-type]  # keyword table of the test


def test_unused_agent_made_skill_is_archived() -> None:
    [action] = plan([skill()], TODAY, RULES, STARTS)
    assert action.kind == "archive"
    assert action.idle_sessions == 60


def test_few_sessions_mean_no_archive_only_stale() -> None:
    [action] = plan([skill()], TODAY, RULES, STARTS[:3])
    assert action.kind == "stale"


def test_recent_use_keeps_a_skill() -> None:
    assert plan([skill(last_used="2026-12-01")], TODAY, RULES, STARTS) == []


def test_young_skills_are_never_archived() -> None:
    assert plan([skill(created="2026-12-01", last_used="")], TODAY, RULES, STARTS) == []
    [action] = plan([skill(created="2026-11-20", last_used="")], TODAY, RULES, STARTS)
    assert action.kind == "stale"


def test_hand_written_pinned_and_locked_are_only_reported() -> None:
    for kw in ({"origin": ""}, {"pinned": True}, {"locked": True}):
        [action] = plan([skill(**kw)], TODAY, RULES, STARTS)
        assert action.kind == "stale"
        assert not action.managed


def test_flat_files_and_unknown_dates_are_skipped() -> None:
    assert plan([skill(flat=True), skill(created="", last_used="")], TODAY, RULES, STARTS) == []


def test_archive_can_be_switched_off() -> None:
    off = CuratorRules(
        auto_archive=False, archive_after_sessions=30, archive_after_days=30, stale_after_days=14
    )
    assert plan([skill()], TODAY, off, STARTS)[0].kind == "stale"


def test_managed_and_last_activity() -> None:
    assert managed(skill())
    assert not managed(skill(flat=True))
    assert last_activity(skill(created="bad", last_used="")) is None
    assert last_activity(skill()) == date(2026, 1, 2)
