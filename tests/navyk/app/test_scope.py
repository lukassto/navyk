# SPDX-License-Identifier: MIT
"""skills.scope = user writes class-level skills to ~/.claude/skills, with every guard kept."""

from navyk.app import staging
from navyk.app.pipeline import Context, process
from navyk.app.skill_plan import prepare_archive, prepare_skill
from navyk.core.codes import ErrorCode
from navyk.core.models import TAINTED, Evidence, Proposal, Provenance
from navyk.core.result import Err, Ok
from tests.fakes.scenes import FACTS, QUOTE, clean, skill_text
from tests.fakes.world import PROJECT, World, make_world

USER_SKILLS = "/home/owner/.claude/skills"
CREATE = Proposal(
    kind="create",
    skill="uv-habits",
    text=skill_text("uv-habits", origin=""),
    reason="always use uv for python builds",
    evidence=(QUOTE,),
)


def _ctx(prov: Provenance | None = None) -> Context:
    return Context(PROJECT, prov or clean(), FACTS, "always use uv for python")


def _world(approval: str = "on") -> World:
    return make_world(
        f'[skills]\nscope = "user"\n[policy]\napproval = "{approval}"\nevals = "off"\n'
    )


def test_the_default_scope_is_the_project() -> None:
    w = make_world()
    planned = prepare_skill(w.deps, PROJECT, CREATE, clean())
    assert isinstance(planned, Ok)
    assert planned.value.target.startswith(f"{PROJECT}/.claude/skills/")


def test_user_scope_plans_into_the_home_skills_folder() -> None:
    w = _world()
    planned = prepare_skill(w.deps, PROJECT, CREATE, clean())
    assert isinstance(planned, Ok)
    assert planned.value.target == f"{USER_SKILLS}/uv-habits/SKILL.md"
    assert planned.value.root == "/home/owner"


def test_user_scope_without_approval_refuses_every_write() -> None:
    w = _world("off")
    out = process(w.deps, CREATE, _ctx())
    assert out.status == "rejected"
    assert out.failure is not None
    assert out.failure.code is ErrorCode.SCOPE_APPROVAL
    assert not w.fs.exists(USER_SKILLS)


def test_a_tainted_write_in_user_scope_is_refused_without_approval() -> None:
    w = _world("off")
    out = process(w.deps, CREATE, _ctx(Provenance(TAINTED, "s1", "review")))
    assert out.failure is not None
    assert out.failure.code is ErrorCode.SCOPE_APPROVAL


def test_with_approval_on_the_write_waits_and_lands_in_the_user_folder_when_approved() -> None:
    w = _world("on")
    out = process(w.deps, CREATE, _ctx())
    assert out.status == "staged"
    assert not w.fs.exists(f"{USER_SKILLS}/uv-habits")
    done = staging.approve(w.deps, out.staged_id)
    assert isinstance(done, Ok)
    assert w.fs.is_file(f"{USER_SKILLS}/uv-habits/SKILL.md")


def test_hand_written_user_skills_are_never_patched() -> None:
    w = _world()
    w.fs.write_text(f"{USER_SKILLS}/mine/SKILL.md", skill_text("mine", origin=""))
    patch = Proposal(
        kind="patch",
        skill="mine",
        old="1. Run the build.",
        new="1. Run it twice.",
        evidence=(Evidence("quote", "always use uv for python"),),
    )
    planned = prepare_skill(w.deps, PROJECT, patch, clean())
    assert isinstance(planned, Err)
    assert planned.failure.code is ErrorCode.SKILL_HAND_WRITTEN


def test_archive_goes_to_the_user_archive() -> None:
    w = _world()
    w.fs.write_text(f"{USER_SKILLS}/old/SKILL.md", skill_text("old"))
    planned = prepare_archive(w.deps, PROJECT, "old")
    assert isinstance(planned, Ok)
    assert planned.value.moves[0][1].startswith("/home/owner/.claude/skills-archive/")
