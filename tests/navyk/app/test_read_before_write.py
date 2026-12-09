# SPDX-License-Identifier: MIT
"""A change to an existing skill needs the pass to have been shown the skill's current text."""

import json

from navyk.app import curator, review, seen
from navyk.app.apply_drafts import apply_drafts
from navyk.app.pipeline import Context, process
from navyk.app.seen import shown_skills
from navyk.core import seen as core_seen
from navyk.core.codes import ErrorCode
from navyk.core.models import CLEAN, Proposal, Provenance, SessionFacts
from navyk.core.result import Ok
from tests.fakes.scenes import SKILLS, add_skill, clean, proposal, queue_session
from tests.fakes.world import PROJECT, World, make_world
from tests.navyk.app.test_review import PATCH, writes

GROUND = "always use uv for python"


def ctx(seals: dict[str, str] | None) -> Context:
    return Context(PROJECT, clean(), SessionFacts(owner_text=GROUND), GROUND, seals=seals)


def code(w: World, p: Proposal, seals: dict[str, str] | None) -> ErrorCode | None:
    out = process(w.deps, p, ctx(seals))
    return out.failure.code if out.failure else None


def test_the_digest_shows_the_text_and_fingerprints_it() -> None:
    w = make_world()
    path = add_skill(w)
    shown = shown_skills(w.deps, PROJECT)
    assert shown.seals == {"deploy": core_seen.fingerprint(w.fs.files[path])}
    assert "| 1. Run the build." in shown.lines
    assert "### deploy" in shown.lines


def test_hand_written_skills_and_large_skills_are_not_shown() -> None:
    w = make_world("[digest]\nskills_max_chars = 100\n")
    add_skill(w, "mine", body="x" * 500)
    add_skill(w, "theirs", origin="")
    assert shown_skills(w.deps, PROJECT).seals == {}


def test_a_patch_of_a_skill_the_pass_was_shown_is_applied() -> None:
    w = make_world()
    add_skill(w)
    seals = dict(shown_skills(w.deps, PROJECT).seals or {})
    assert code(w, proposal(), seals) is None


def test_a_patch_of_a_skill_the_pass_was_not_shown_is_refused() -> None:
    w = make_world()
    path = add_skill(w)
    before = w.fs.files[path]
    assert code(w, proposal(), {}) is ErrorCode.SKILL_NOT_READ
    assert code(w, proposal(), {"other": "0" * 64}) is ErrorCode.SKILL_NOT_READ
    assert w.fs.files[path] == before


def test_a_skill_that_changed_after_the_digest_is_refused() -> None:
    w = make_world()
    path = add_skill(w)
    seals = dict(shown_skills(w.deps, PROJECT).seals or {})
    w.fs.write_text(path, w.fs.files[path] + "2. Test it.\n")
    assert code(w, proposal(), seals) is ErrorCode.SKILL_NOT_READ


def test_a_second_patch_in_the_same_pass_is_refused() -> None:
    w = make_world()
    add_skill(w)
    seals = dict(shown_skills(w.deps, PROJECT).seals or {})
    assert code(w, proposal(), seals) is None
    again = proposal(old="1. Run the build with uv.", new="1. Build with uv.")
    assert code(w, again, seals) is ErrorCode.SKILL_NOT_READ


def test_an_archive_and_a_support_file_need_the_same_reading() -> None:
    w = make_world()
    add_skill(w)
    archive = Proposal(kind="archive", skill="deploy")
    write = Proposal(
        kind="write_file",
        skill="deploy",
        file="references/a.md",
        text="t",
        reason="always use uv for python builds",
        evidence=proposal().evidence,
    )
    # Only the curator may archive, so the archive comes from a curator pass.
    curated = Context(PROJECT, Provenance(CLEAN, "", "curator"), None, "", seals={})
    refused = process(w.deps, archive, curated).failure
    assert refused is not None
    assert refused.code is ErrorCode.SKILL_NOT_READ
    assert code(w, write, {}) is ErrorCode.SKILL_NOT_READ
    assert code(w, write, dict(shown_skills(w.deps, PROJECT).seals or {})) is None


def test_other_refusals_keep_their_own_code() -> None:
    w = make_world()
    add_skill(w, "theirs", origin="")
    assert code(w, proposal(skill="theirs"), {}) is ErrorCode.SKILL_HAND_WRITTEN
    assert code(w, proposal(skill="ghost"), {}) is ErrorCode.SKILL_MISSING


def test_a_new_skill_needs_no_reading() -> None:
    w = make_world("[policy]\nevals = 'off'\n")
    text = "---\nname: fresh\ndescription: Does a thing. Use when asked.\n---\n# Fresh\n1. Go.\n"
    create = Proposal(
        kind="create",
        skill="fresh",
        text=text,
        reason=proposal().reason,
        evidence=proposal().evidence,
    )
    assert code(w, create, {}) is None


def test_without_seals_nothing_is_checked() -> None:
    w = make_world()
    add_skill(w)
    assert code(w, proposal(), None) is None


def test_a_full_review_refuses_a_skill_that_changed_while_the_model_ran() -> None:
    w = make_world()
    path = add_skill(w)
    queue_session(w)
    draft = writes(w, ("01.json", PATCH))

    def script(request: object) -> None:
        w.fs.write_text(path, w.fs.files[path] + "2. Test it.\n")
        draft(request)  # type: ignore[arg-type]  # the fake passes a ReviewRequest

    w.reviewer.script = script
    done = review.run_review(w.deps, "s1")
    assert isinstance(done, Ok)
    [outcome] = done.value.outcomes
    assert outcome.failure is not None
    assert outcome.failure.code is ErrorCode.SKILL_NOT_READ


def test_the_digest_of_a_review_carries_the_skill_text() -> None:
    w = make_world()
    add_skill(w)
    queue_session(w)
    captured: list[str] = []
    w.reviewer.script = lambda _r: captured.append(w.fs.files["/state/navyk/digests/s1.md"])
    review.run_review(w.deps, "s1")
    assert "## Current text of agent-made skills" in captured[0]
    assert "| 1. Run the build." in captured[0]


def test_a_manual_review_uses_the_fingerprints_stored_with_the_digest() -> None:
    w = make_world()
    path = add_skill(w)
    row = queue_session(w)
    folder = f"/state/navyk/drafts/{row.session_id}"
    w.fs.write_text(f"{folder}/01.json", json.dumps(PATCH))
    seen.save(w.deps, "s1", dict(shown_skills(w.deps, PROJECT).seals or {}))
    w.fs.write_text(path, w.fs.files[path] + "2. Test it.\n")  # changed after the digest
    done = review.apply_session(w.deps, row)
    assert isinstance(done, Ok)
    assert done.value.outcomes[0].failure is not None
    assert not w.fs.exists("/state/navyk/digests/s1.seen.json")


def test_a_manual_apply_without_a_stored_digest_changes_no_skill() -> None:
    w = make_world()
    add_skill(w)
    row = queue_session(w)
    w.fs.write_text("/state/navyk/drafts/s1/01.json", json.dumps(PATCH))
    done = review.apply_session(w.deps, row)
    assert isinstance(done, Ok)
    assert done.value.outcomes[0].status == "rejected"
    w.fs.write_text("/state/navyk/digests/s1.seen.json", "not json")
    assert seen.saved(w.deps, "s1") == {}
    w.fs.write_text("/state/navyk/digests/s1.seen.json", '{"a": 1}')
    assert seen.saved(w.deps, "s1") == {}


def test_the_curator_is_held_to_the_same_rule() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    archive = {"kind": "archive", "skill": "a"}
    folder = "/state/navyk/drafts/curate--work-project"
    w.fs.write_text(f"{folder}/01.json", json.dumps(archive))
    assert curator.apply_curator_drafts(w.deps, PROJECT, {}) == 1
    assert w.fs.is_file(f"{SKILLS}/a/SKILL.md")
    w.fs.write_text(f"{folder}/01.json", json.dumps(archive))
    seals = dict(shown_skills(w.deps, PROJECT).seals or {})
    assert curator.apply_curator_drafts(w.deps, PROJECT, seals) == 1
    assert not w.fs.exists(f"{SKILLS}/a")
    text = curator.inventory_text(w.deps, PROJECT, shown_skills(w.deps, PROJECT))
    assert "# Current text of agent-made skills" in text


def test_apply_drafts_with_no_seals_still_works_for_old_callers() -> None:
    w = make_world()
    out = apply_drafts(w.deps, "/state/navyk/drafts/none", Context(PROJECT, clean(), None, ""))
    assert out.outcomes == ()
