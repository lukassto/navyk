# SPDX-License-Identifier: MIT
"""Planning skill changes: confinement, ownership, provenance stamping and lint."""

from navyk.app.skill_plan import prepare_archive, prepare_skill
from navyk.core import frontmatter
from navyk.core.codes import ErrorCode
from navyk.core.models import TAINTED, EvalCase, Proposal, Provenance
from navyk.core.plan import Plan
from navyk.core.result import Err, Ok, Result
from tests.fakes.scenes import SKILLS, add_skill, clean, proposal, skill_text
from tests.fakes.world import PROJECT, World, make_world

NEW_SKILL = skill_text("fresh", origin="", extra="").replace("created: 2026-01-01\n", "")
CASE = EvalCase("Case One", "do it", "it works")


def plan(w: World, p: Proposal, prov: Provenance | None = None) -> Result[Plan]:
    return prepare_skill(w.deps, PROJECT, p, prov or clean())


def code(result: object) -> ErrorCode:
    assert isinstance(result, Err)
    return result.failure.code


def test_create_stamps_provenance_and_adds_eval_files() -> None:
    w = make_world()
    p = proposal(
        kind="create",
        skill="fresh",
        text=NEW_SKILL.replace("name: fresh", "name: fresh\norigin: someone"),
        eval_cases=(CASE,),
    )
    done = plan(w, p)
    assert isinstance(done, Ok)
    meta, _ = frontmatter.parse(done.value.writes[0].text)
    assert (meta["origin"], meta["provenance"], meta["source_session"]) == ("navyk", "clean", "s1")
    assert meta["created"] == "2026-12-08"
    assert done.value.created == (f"{SKILLS}/fresh",)
    assert done.value.eval_pending
    assert {x.path.removeprefix(f"{SKILLS}/fresh/") for x in done.value.writes} == {
        "SKILL.md",
        "evals/case-one/prompt.md",
        "evals/case-one/graders/criteria.md",
    }


def test_a_case_may_only_call_the_skill_so_the_answer_cannot_come_from_project_files() -> None:
    w = make_world()
    done = plan(w, proposal(kind="create", skill="fresh", text=NEW_SKILL, eval_cases=(CASE,)))
    assert isinstance(done, Ok)
    prompt = next(x.text for x in done.value.writes if x.path.endswith("case-one/prompt.md"))
    assert "allowed_tools: [Skill]" in prompt
    assert "Read" not in prompt


def test_create_marks_tainted_provenance_and_skips_evals_when_off() -> None:
    w = make_world("[policy]\nevals = 'off'\n")
    done = plan(
        w,
        proposal(kind="create", skill="fresh", text=NEW_SKILL, eval_cases=(CASE,)),
        Provenance(TAINTED, "s9"),
    )
    assert isinstance(done, Ok)
    assert frontmatter.parse(done.value.writes[0].text)[0]["provenance"] == "tainted"
    assert not done.value.eval_pending


def test_create_refusals() -> None:
    w = make_world()
    add_skill(w, "deploy")
    assert (
        code(plan(w, proposal(kind="create", skill="deploy", text=NEW_SKILL)))
        is ErrorCode.SKILL_EXISTS
    )
    assert (
        code(plan(w, proposal(kind="create", skill="fresh", text="no frontmatter")))
        is ErrorCode.SKILL_FRONTMATTER
    )
    bad = NEW_SKILL.replace("description: Deploys the app. Use when releasing.\n", "")
    assert code(plan(w, proposal(kind="create", skill="fresh", text=bad))) is ErrorCode.LINT_FAILED
    for name in ("Bad Name", "../x", "", "x" * 70):
        assert (
            code(plan(w, proposal(kind="create", skill=name, text=NEW_SKILL)))
            is ErrorCode.SKILL_NAME
        )


def test_a_skill_folder_that_links_out_is_refused() -> None:
    w = make_world()
    add_skill(w, "deploy")
    w.fs.links[f"{SKILLS}/deploy"] = "/etc/elsewhere"
    assert code(plan(w, proposal())) is ErrorCode.SKILL_PATH


def test_patch_changes_exactly_one_span() -> None:
    w = make_world()
    add_skill(w)
    done = plan(w, proposal())
    assert isinstance(done, Ok)
    assert "with uv" in done.value.writes[0].text
    assert done.value.snapshot_rels == (".claude/skills/deploy",)
    assert code(plan(w, proposal(old="not there"))) is ErrorCode.PATCH_NO_MATCH


def test_hand_written_pinned_and_locked_skills_are_untouched() -> None:
    w = make_world()
    add_skill(w, "mine", origin="")
    add_skill(w, "pin", extra="pinned: true\n")
    add_skill(w, "lock", extra="locked: true\n")
    expected = {
        "mine": ErrorCode.SKILL_HAND_WRITTEN,
        "pin": ErrorCode.SKILL_PROTECTED,
        "lock": ErrorCode.SKILL_PROTECTED,
    }
    for name, error in expected.items():
        assert code(plan(w, proposal(skill=name))) is error
        assert (
            code(plan(w, proposal(kind="write_file", skill=name, file="references/a.md", text="x")))
            is error
        )
        assert code(prepare_archive(w.deps, PROJECT, name)) is ErrorCode.ARCHIVE_FORBIDDEN


def test_a_missing_skill() -> None:
    w = make_world()
    assert code(plan(w, proposal())) is ErrorCode.SKILL_MISSING
    assert code(prepare_archive(w.deps, PROJECT, "gone")) is ErrorCode.SKILL_MISSING


def test_patching_a_tainted_skill_text_marks_it_tainted() -> None:
    w = make_world()
    add_skill(w)
    done = plan(w, proposal(), Provenance(TAINTED, "s9"))
    assert isinstance(done, Ok)
    assert frontmatter.parse(done.value.writes[0].text)[0]["provenance"] == "tainted"


def test_patching_a_support_file_of_a_tainted_session_marks_the_skill_too() -> None:
    w = make_world()
    add_skill(w)
    w.fs.write_text(f"{SKILLS}/deploy/references/a.md", "old text\n")
    p = proposal(file="references/a.md", old="old text", new="new text")
    done = plan(w, p, Provenance(TAINTED, "s9"))
    assert isinstance(done, Ok)
    assert [x.path.rsplit("/", 1)[-1] for x in done.value.writes] == ["SKILL.md", "a.md"]


def test_patch_paths_cannot_escape() -> None:
    w = make_world()
    add_skill(w)
    for file in (
        "../other/SKILL.md",
        "/etc/passwd",
        "notes/x.md",
        "references/../../x.md",
        "references/missing.md",
    ):
        assert code(plan(w, proposal(file=file))) is ErrorCode.SKILL_PATH


def test_patch_that_breaks_lint_is_refused() -> None:
    w = make_world()
    add_skill(w)
    p = proposal(old="description: Deploys the app. Use when releasing.\n", new="")
    assert code(plan(w, p)) is ErrorCode.LINT_FAILED


def test_write_file_adds_and_replaces_support_files() -> None:
    w = make_world()
    add_skill(w)
    new = plan(w, proposal(kind="write_file", file="references/a.md", text="x"))
    assert isinstance(new, Ok)
    assert new.value.created == (f"{SKILLS}/deploy/references/a.md",)
    w.fs.write_text(f"{SKILLS}/deploy/references/a.md", "old")
    again = plan(w, proposal(kind="write_file", file="references/a.md", text="y"))
    assert isinstance(again, Ok)
    assert again.value.created == ()
    for file in ("SKILL.md", "../x.md", "other/x.md"):
        assert (
            code(plan(w, proposal(kind="write_file", file=file, text="x"))) is ErrorCode.SKILL_PATH
        )


def test_archive_moves_to_a_dated_folder_without_clobbering() -> None:
    w = make_world()
    add_skill(w)
    w.fs.write_text(f"{PROJECT}/.claude/skills-archive/2026-12-08/deploy/SKILL.md", "earlier")
    done = prepare_archive(w.deps, PROJECT, "deploy")
    assert isinstance(done, Ok)
    assert done.value.moves == (
        (f"{SKILLS}/deploy", f"{PROJECT}/.claude/skills-archive/2026-12-08/deploy-2"),
    )
    routed = plan(w, proposal(kind="archive"))
    assert isinstance(routed, Ok)


def test_a_support_file_that_links_out_is_refused() -> None:
    w = make_world()
    add_skill(w, "deploy")
    w.fs.write_text(f"{SKILLS}/deploy/references/a.md", "old")
    w.fs.links[f"{SKILLS}/deploy/references/a.md"] = "/etc/elsewhere/a.md"
    write = proposal(kind="write_file", file="references/a.md", text="x")
    assert code(plan(w, write)) is ErrorCode.SKILL_PATH
    patch = proposal(file="references/a.md", old="old", new="new")
    assert code(plan(w, patch)) is ErrorCode.SKILL_PATH
    w.fs.links[f"{SKILLS}/deploy/SKILL.md"] = "/etc/elsewhere/SKILL.md"
    assert code(plan(w, proposal())) is ErrorCode.SKILL_PATH
