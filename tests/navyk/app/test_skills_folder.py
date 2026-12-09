# SPDX-License-Identifier: MIT
"""Setup and doctor create a missing skills folder and say so once."""

from navyk.app import doctor, skills_folder
from navyk.app.setup import run_setup
from tests.fakes.world import PLUGIN, PROJECT, make_world


def test_a_missing_skills_folder_is_created_and_announced_once() -> None:
    w = make_world()
    w.env.cwd = lambda: PROJECT  # type: ignore[method-assign]  # the fake is already there
    first = skills_folder.note_for_here(w.deps)
    assert f"{PROJECT}/.claude/skills" in first
    assert "restart" in first
    assert "/reload-skills" in first
    assert w.fs.is_dir(f"{PROJECT}/.claude/skills")
    assert skills_folder.note_for_here(w.deps) == ""


def test_an_existing_folder_is_left_alone() -> None:
    w = make_world()
    w.fs.write_text(f"{PROJECT}/.claude/skills/x/SKILL.md", "x")
    assert skills_folder.note_for_here(w.deps) == ""


def test_doctor_creates_it_and_says_so() -> None:
    w = make_world()
    assert "/reload-skills" in doctor.report(w.deps)
    assert "/reload-skills" not in doctor.report(w.deps)


def test_setup_reports_the_created_folder() -> None:
    w = make_world()
    w.fs.write_text(
        "/plugin/navyk/config/defaults.toml",
        (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8"),
    )
    done = run_setup(w.deps)
    assert done.value.skills_folder == f"{PROJECT}/.claude/skills"  # type: ignore[union-attr]  # Ok
    assert run_setup(w.deps).value.skills_folder == ""  # type: ignore[union-attr]  # Ok


def test_the_user_scope_folder_is_the_one_made() -> None:
    w = make_world('[skills]\nscope = "user"\n')
    assert skills_folder.ensure(w.deps, PROJECT) == "/home/owner/.claude/skills"
