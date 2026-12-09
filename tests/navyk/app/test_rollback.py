# SPDX-License-Identifier: MIT
"""Rollback restores from the snapshot and never touches the ledger or the archive."""

from navyk.app.commit import CommitMeta, commit
from navyk.app.memory_plan import prepare_memory
from navyk.app.rollback import rollback
from navyk.app.skill_plan import prepare_archive, prepare_skill
from navyk.core.codes import ErrorCode
from navyk.core.models import Proposal
from navyk.core.result import Err, Ok
from tests.fakes.scenes import SKILLS, add_skill, clean, proposal, skill_text
from tests.fakes.world import PROJECT, World, make_world

META = CommitMeta(PROJECT, clean())


def _apply(w: World, p: Proposal) -> int:
    planned = prepare_skill(w.deps, PROJECT, p, clean())
    assert isinstance(planned, Ok)
    done = commit(w.deps, planned.value, META)
    assert isinstance(done, Ok)
    return done.value


def test_a_patch_is_restored_and_the_rollback_is_recorded() -> None:
    w = make_world()
    path = add_skill(w)
    before = w.fs.files[path]
    ledger_id = _apply(w, proposal())
    assert w.fs.files[path] != before
    done = rollback(w.deps, ledger_id)
    assert isinstance(done, Ok)
    assert w.fs.files[path] == before
    assert [e["action"] for e in w.ledger.rows] == ["patch", "rollback"]
    assert w.ledger.rows[1]["rollback_of"] == ledger_id


def test_a_created_skill_is_shelved_in_the_archive_not_deleted() -> None:
    w = make_world()
    text = skill_text("fresh", origin="").replace("created: 2026-01-01\n", "")
    ledger_id = _apply(w, proposal(kind="create", skill="fresh", text=text))
    done = rollback(w.deps, ledger_id)
    assert isinstance(done, Ok)
    assert not w.fs.exists(f"{SKILLS}/fresh")
    assert w.fs.is_file(f"{PROJECT}/.claude/skills-archive/2026-12-08/fresh/SKILL.md")


def test_an_archived_skill_comes_back_and_the_archive_copy_stays() -> None:
    w = make_world()
    add_skill(w)
    planned = prepare_archive(w.deps, PROJECT, "deploy")
    assert isinstance(planned, Ok)
    done = commit(w.deps, planned.value, META)
    assert isinstance(done, Ok)
    assert isinstance(rollback(w.deps, done.value), Ok)
    assert w.fs.is_file(f"{SKILLS}/deploy/SKILL.md")
    assert w.fs.is_file(f"{PROJECT}/.claude/skills-archive/2026-12-08/deploy/SKILL.md")


def test_a_memory_fact_is_rolled_back() -> None:
    w = make_world()
    fact = Proposal(
        kind="memory", skill="tabs", memory_type="user", description="Prefers tabs", text="x"
    )
    planned = prepare_memory(w.deps, PROJECT, fact, clean())
    assert isinstance(planned, Ok)
    done = commit(w.deps, planned.value, META)
    assert isinstance(done, Ok)
    assert isinstance(rollback(w.deps, done.value), Ok)
    folder = "/state/projects/-work-project"
    assert not w.fs.exists(f"{folder}/memory/tabs.md")
    assert w.fs.is_file(f"{folder}/memory-archive/2026-12-08/tabs.md")


def test_second_rollback_unknown_and_non_change_entries_are_refused() -> None:
    w = make_world()
    add_skill(w)
    ledger_id = _apply(w, proposal())
    rollback(w.deps, ledger_id)
    cases = {
        ledger_id: ErrorCode.ROLLBACK_DONE,
        99: ErrorCode.ROLLBACK_NOT_FOUND,
        2: ErrorCode.ROLLBACK_NOT_FOUND,
    }
    for target, expected in cases.items():
        result = rollback(w.deps, target)
        assert isinstance(result, Err)
        assert result.failure.code is expected


def test_a_pruned_snapshot_is_reported() -> None:
    w = make_world()
    add_skill(w)
    ledger_id = _apply(w, proposal())
    w.snapshots.taken.clear()
    result = rollback(w.deps, ledger_id)
    assert isinstance(result, Err)
    assert result.failure.code is ErrorCode.ROLLBACK_NO_SNAPSHOT


def test_io_failures_are_error_codes() -> None:
    w = make_world()
    add_skill(w)
    ledger_id = _apply(w, proposal())
    w.snapshots.fail = True
    broken_restore = rollback(w.deps, ledger_id)
    assert isinstance(broken_restore, Err)
    assert broken_restore.failure.code is ErrorCode.IO_WRITE
    w.snapshots.fail = False
    text = skill_text("fresh", origin="").replace("created: 2026-01-01\n", "")
    created = _apply(w, proposal(kind="create", skill="fresh", text=text))
    w.fs.broken.add("skills-archive")
    broken_move = rollback(w.deps, created)
    assert isinstance(broken_move, Err)
