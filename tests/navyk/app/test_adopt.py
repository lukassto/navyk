# SPDX-License-Identifier: MIT
"""Adopting a hand-written skill: snapshot, ledger entry, refusals, rollback."""

from navyk.app import adopt, review, rollback
from navyk.core.codes import ErrorCode
from navyk.core.frontmatter import parse
from navyk.core.result import Err, Ok
from tests.fakes.scenes import SKILLS, add_skill, queue_session
from tests.fakes.world import PROJECT, World, make_world
from tests.navyk.app.test_review import PATCH, writes

MD = f"{SKILLS}/deploy/SKILL.md"


def _hand(w: World, **kw: str) -> None:
    add_skill(w, origin="", **kw)


def _code(result: object) -> ErrorCode:
    assert isinstance(result, Err)
    return result.failure.code


def test_adopt_marks_the_skill_after_a_snapshot_and_writes_a_ledger_entry() -> None:
    w = make_world()
    _hand(w)
    done = adopt.adopt(w.deps, PROJECT, "deploy")
    assert isinstance(done, Ok)
    meta = parse(w.fs.files[MD])[0]
    assert meta["origin"] == "navyk"
    assert meta["provenance"] == "clean"
    assert meta["adopted"] == w.deps.today()
    assert meta["created"] == "2026-01-01"  # an existing date is kept
    [entry] = w.ledger.entries()
    assert entry["action"] == "adopt"
    assert entry["label"] == "deploy"
    assert entry["snapshot"]
    assert entry["approved_by"] == "owner"


def test_an_adopted_skill_can_be_patched_by_a_later_review() -> None:
    w = make_world()
    _hand(w)
    adopt.adopt(w.deps, PROJECT, "deploy")
    queue_session(w)
    w.reviewer.script = writes(w, ("01.json", PATCH))
    done = review.run_review(w.deps, "s1")
    assert isinstance(done, Ok)
    assert [o.status for o in done.value.outcomes] == ["applied"]
    meta = parse(w.fs.files[MD])[0]
    assert meta["adopted"] == w.deps.today()  # the patch kept the protected key


def test_hand_written_skills_stay_untouched_without_adoption() -> None:
    w = make_world()
    _hand(w)
    queue_session(w)
    w.reviewer.script = writes(w, ("01.json", PATCH))
    done = review.run_review(w.deps, "s1")
    assert isinstance(done, Ok)
    assert [o.status for o in done.value.outcomes] == ["rejected"]
    assert "with uv" not in w.fs.files[MD]


def test_unadopt_reverses_and_rollback_restores_the_exact_text() -> None:
    w = make_world()
    _hand(w)
    before = w.fs.files[MD]
    first = adopt.adopt(w.deps, PROJECT, "deploy")
    assert isinstance(first, Ok)
    second = adopt.unadopt(w.deps, PROJECT, "deploy")
    assert isinstance(second, Ok)
    meta = parse(w.fs.files[MD])[0]
    assert "origin" not in meta
    assert "adopted" not in meta
    assert "provenance" not in meta
    assert w.ledger.entries()[-1]["action"] == "unadopt"
    adopted_again = adopt.adopt(w.deps, PROJECT, "deploy")
    assert isinstance(adopted_again, Ok)
    done = rollback.rollback(w.deps, adopted_again.value)
    assert isinstance(done, Ok)
    assert parse(w.fs.files[MD])[0].get("origin") is None
    assert w.fs.files[MD].startswith("---\nname: deploy")
    assert before.splitlines()[1] == w.fs.files[MD].splitlines()[1]


def test_refusals_for_managed_protected_missing_and_linked_skills() -> None:
    w = make_world()
    add_skill(w, "made")  # origin navyk
    add_skill(w, "pinned", origin="", extra="pinned: true\n")
    add_skill(w, "locked", origin="", extra="locked: true\n")
    add_skill(w, "foreign", origin="github")
    assert _code(adopt.adopt(w.deps, PROJECT, "made")) is ErrorCode.SKILL_MANAGED
    assert _code(adopt.adopt(w.deps, PROJECT, "foreign")) is ErrorCode.SKILL_MANAGED
    assert _code(adopt.adopt(w.deps, PROJECT, "pinned")) is ErrorCode.SKILL_PROTECTED
    assert _code(adopt.adopt(w.deps, PROJECT, "locked")) is ErrorCode.SKILL_PROTECTED
    assert _code(adopt.adopt(w.deps, PROJECT, "nope")) is ErrorCode.SKILL_MISSING
    assert _code(adopt.adopt(w.deps, PROJECT, "Bad Name")) is ErrorCode.SKILL_NAME
    assert _code(adopt.unadopt(w.deps, PROJECT, "made")) is ErrorCode.SKILL_NOT_ADOPTED
    assert _code(adopt.unadopt(w.deps, PROJECT, "pinned")) is ErrorCode.SKILL_PROTECTED
    assert w.ledger.entries() == []


def test_a_symlinked_skill_folder_is_refused() -> None:
    w = make_world()
    add_skill(w, "linked", origin="")
    w.fs.links[f"{SKILLS}/linked"] = "/elsewhere/linked"
    assert _code(adopt.adopt(w.deps, PROJECT, "linked")) is ErrorCode.SKILL_SYMLINK
    assert _code(adopt.unadopt(w.deps, PROJECT, "linked")) is ErrorCode.SKILL_SYMLINK
    add_skill(w, "inner", origin="")
    w.fs.links[f"{SKILLS}/inner/SKILL.md"] = "/elsewhere/SKILL.md"
    assert _code(adopt.adopt(w.deps, PROJECT, "inner")) is ErrorCode.SKILL_SYMLINK
    assert w.ledger.entries() == []


def test_hidden_characters_secrets_and_lint_errors_stop_the_adoption() -> None:
    w = make_world()
    add_skill(w, "hidden", origin="", body="# Deploy\nrun it\u202e now\n")
    key = "AK" + "IA" + "QWERTYUIOPASDFGH"
    add_skill(w, "leaky", origin="", body=f"# Deploy\nkey {key}\n")
    add_skill(w, "tools", origin="", extra="allowed-tools: Bash\n")
    assert _code(adopt.adopt(w.deps, PROJECT, "hidden")) is ErrorCode.SCAN_HIDDEN_CHARS
    assert _code(adopt.adopt(w.deps, PROJECT, "leaky")) is ErrorCode.SCAN_SECRET
    assert _code(adopt.adopt(w.deps, PROJECT, "tools")) is ErrorCode.LINT_FAILED
    assert "origin" not in parse(w.fs.files[f"{SKILLS}/hidden/SKILL.md"])[0]


def test_a_skill_without_frontmatter_is_refused_and_a_failed_write_changes_nothing() -> None:
    w = make_world()
    w.fs.write_text(MD, "# no frontmatter\n")
    assert _code(adopt.adopt(w.deps, PROJECT, "deploy")) is ErrorCode.LINT_FAILED
    _hand(w)
    w.fs.broken.add("deploy/SKILL.md")
    assert isinstance(adopt.adopt(w.deps, PROJECT, "deploy"), Err)
    assert w.ledger.entries() == []
