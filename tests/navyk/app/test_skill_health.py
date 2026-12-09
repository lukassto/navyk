# SPDX-License-Identifier: MIT
"""`navyk skills` flags damaged skills and proposals that wait too long."""

import json

from navyk.app.pipeline import Context, process
from navyk.app.skills_view import survey
from navyk.entry.format import skills_json, skills_text
from tests.fakes.scenes import FACTS, SKILLS, add_skill, clean, proposal
from tests.fakes.world import PROJECT, make_world


def test_unreadable_frontmatterless_and_lint_failing_skills_are_flagged() -> None:
    w = make_world()
    add_skill(w, "fine")
    w.fs.write_text(f"{SKILLS}/plain/SKILL.md", "no frontmatter at all\n")
    long_name = "x" * 70
    w.fs.write_text(
        f"{SKILLS}/bad/SKILL.md", f"---\nname: {long_name}\ndescription: d\n---\nbody\n"
    )
    w.fs.write_text(f"{SKILLS}/gone/SKILL.md", "---\nname: gone\ndescription: d\n---\nx\n")
    w.fs.broken.add("gone/SKILL.md")
    found = survey(w.deps, PROJECT)
    names = dict(found.damaged)
    assert set(names) == {"plain", "bad", "gone"}
    assert names["plain"] == "no frontmatter"
    assert names["gone"] == "unreadable"
    assert names["bad"].startswith("lint")
    text = skills_text(w.deps.catalog, found)
    assert "damaged: plain" in text
    assert json.loads(skills_json(found, PROJECT))["damaged"][0]["name"] in names


def test_a_proposal_waiting_longer_than_the_limit_is_stuck() -> None:
    w = make_world("[policy]\napproval = 'on'\n[problems]\nstuck_staged_days = 14\n")
    add_skill(w)
    process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert survey(w.deps, PROJECT).stuck == ()
    w.clock.advance(days=15)
    found = survey(w.deps, PROJECT)
    assert found.stuck == ("deploy",)
    assert "stuck: deploy" in skills_text(w.deps.catalog, found)
    assert json.loads(skills_json(found, PROJECT))["stuck"] == ["deploy"]
