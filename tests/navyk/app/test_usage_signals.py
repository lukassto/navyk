# SPDX-License-Identifier: MIT
"""Use signals per skill: last use, recent uses, patches and reuse after the last patch."""

import json

from navyk.app import curator
from navyk.app.inventory import list_skills, with_usage
from navyk.app.skills_view import survey
from navyk.core.models import SkillInfo
from navyk.core.skillview import REVIEW
from navyk.entry.format import skills_json, skills_text
from tests.fakes.scenes import add_skill
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

BASE = "/state/projects/-work-project"


def _use(w: World, index: int, skill: str, stamp: str) -> None:
    """A session that opens with a prompt and loads one skill at `stamp`."""
    t = Transcript().user("go", stamp).tool("Skill", {"skill": skill})
    t.rows[-2]["timestamp"] = stamp
    w.fs.write_text(f"{BASE}/u{index}.jsonl", t.text())


def _patch(w: World, skill: str, at: str, project: str = PROJECT) -> None:
    w.ledger.append({"at": at, "action": "patch", "label": skill, "project": project})


def _signals(w: World, name: str) -> SkillInfo:
    skills, _ = with_usage(w.deps, PROJECT, list_skills(w.deps, PROJECT))
    return next(s for s in skills if s.name == name)


def test_recent_uses_count_only_the_window() -> None:
    w = make_world()
    add_skill(w, "deploy")
    _use(w, 1, "deploy", "2026-12-05T10:00:00Z")
    _use(w, 2, "deploy", "2026-11-20T10:00:00Z")
    _use(w, 3, "deploy", "2026-09-01T10:00:00Z")
    found = _signals(w, "deploy")
    assert (found.uses, found.recent_uses, found.last_used) == (3, 2, "2026-12-05")


def test_the_window_is_configurable() -> None:
    w = make_world("[curator]\nusage_window_days = 5\n")
    add_skill(w, "deploy")
    _use(w, 1, "deploy", "2026-12-05T10:00:00Z")
    _use(w, 2, "deploy", "2026-11-20T10:00:00Z")
    assert _signals(w, "deploy").recent_uses == 1


def test_patches_come_from_the_ledger_of_this_project_only() -> None:
    w = make_world()
    add_skill(w, "deploy")
    _patch(w, "deploy", "2026-12-01T10:00:00+00:00")
    _patch(w, "deploy", "2026-12-02T10:00:00+00:00")
    _patch(w, "deploy", "2026-12-03T10:00:00+00:00", project="/other")
    _patch(w, "other-skill", "2026-12-03T10:00:00+00:00")
    found = _signals(w, "deploy")
    assert (found.patches, found.last_patched) == (2, "2026-12-02T10:00:00+00:00")
    assert found.reused_after_patch is False


def test_reuse_after_the_last_patch_is_yes_only_for_a_later_use() -> None:
    w = make_world()
    add_skill(w, "deploy")
    _patch(w, "deploy", "2026-12-02T10:00:00+00:00")
    _use(w, 1, "deploy", "2026-12-01T10:00:00Z")
    assert _signals(w, "deploy").reused_after_patch is False
    _use(w, 2, "deploy", "2026-12-03T10:00:00Z")
    assert _signals(w, "deploy").reused_after_patch is True


def test_a_skill_never_patched_has_no_reuse_answer() -> None:
    w = make_world()
    add_skill(w, "deploy")
    _use(w, 1, "deploy", "2026-12-03T10:00:00Z")
    found = _signals(w, "deploy")
    assert (found.patches, found.last_patched, found.reused_after_patch) == (0, "", None)


def _heavily_patched(w: World, *, reused: bool) -> None:
    add_skill(w, "churn")
    for day in (1, 2, 3):
        _patch(w, "churn", f"2026-12-0{day}T10:00:00+00:00")
    _use(w, 1, "churn", "2026-12-07T10:00:00Z" if reused else "2026-11-30T10:00:00Z")
    # a recent session start keeps the skill out of the stale and archive rules
    w.fs.write_text(f"{BASE}/s.jsonl", Transcript().user("go", "2026-12-07T00:00:00Z").text())


def test_heavily_patched_and_not_reused_is_flagged_for_review() -> None:
    w = make_world()
    _heavily_patched(w, reused=False)
    found = survey(w.deps, PROJECT)
    assert found.would_review == ("churn",)
    assert found.rows[0].status == REVIEW
    lines = curator.archive_pass(w.deps, PROJECT)
    assert lines == ["review churn (patched 3 times, not used again since the last patch)"]


def test_reuse_after_patching_clears_the_flag() -> None:
    w = make_world()
    _heavily_patched(w, reused=True)
    assert survey(w.deps, PROJECT).would_review == ()


def test_the_review_threshold_can_be_turned_off() -> None:
    w = make_world("[curator]\nreview_patches = 0\n")
    _heavily_patched(w, reused=False)
    assert survey(w.deps, PROJECT).would_review == ()


def test_a_few_patches_are_not_enough() -> None:
    w = make_world()
    add_skill(w, "calm")
    _patch(w, "calm", "2026-12-01T10:00:00+00:00")
    assert survey(w.deps, PROJECT).would_review == ()


def test_the_listing_shows_the_signals_as_text_and_json() -> None:
    w = make_world()
    _heavily_patched(w, reused=False)
    found = survey(w.deps, PROJECT)
    text = skills_text(w.deps.catalog, found)
    assert "needs a review" in text
    assert (
        "last used 2026-11-30, 1x in 30 days, patched 3x, used again after the last patch: no"
        in text
    )
    assert "1 patched skill(s) were not used again" in text
    document = json.loads(skills_json(found, PROJECT))
    row = document["skills"][0]
    assert (row["recent_uses"], row["patches"], row["reused_after_patch"]) == (1, 3, False)
    assert document["pass"]["review"] == ["churn"]


def test_an_unpatched_skill_shows_no_patch_text_and_never_used_says_never() -> None:
    w = make_world()
    add_skill(w, "plain")
    text = skills_text(w.deps.catalog, survey(w.deps, PROJECT))
    assert "last used never, 0x in 30 days" in text
    assert "patched" not in text


def test_the_curator_inventory_carries_the_signals() -> None:
    w = make_world()
    _heavily_patched(w, reused=False)
    text = curator.inventory_text(w.deps, PROJECT)
    assert "| recent_uses=1 | patches=3 | reused_after_patch=no" in text
    add_skill(w, "fresh")
    assert "reused_after_patch=-" in curator.inventory_text(w.deps, PROJECT)
