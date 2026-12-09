# SPDX-License-Identifier: MIT
from navyk.app.commit import CommitMeta, commit
from navyk.app.skill_plan import prepare_archive, prepare_skill
from navyk.core.codes import ErrorCode
from navyk.core.plan import Plan
from navyk.core.result import Err, Ok
from tests.fakes.scenes import SKILLS, add_skill, clean, proposal
from tests.fakes.world import PROJECT, World, make_world

META = CommitMeta(PROJECT, clean(), ("evidence text",))


def _plan(w: World) -> Plan:
    done = prepare_skill(w.deps, PROJECT, proposal(), clean())
    assert isinstance(done, Ok)
    return done.value


def test_snapshot_first_then_write_then_ledger() -> None:
    w = make_world()
    path = add_skill(w)
    before = w.fs.files[path]
    done = commit(w.deps, _plan(w), META)
    assert done == Ok(1)
    assert "with uv" in w.fs.files[path]
    [entry] = w.ledger.rows
    assert entry["action"] == "patch"
    assert entry["evidence"] == ["evidence text"]
    assert entry["snapshot_root"] == PROJECT
    assert w.snapshots.taken[entry["snapshot"]][path] == before


def test_a_failed_write_restores_the_snapshot_and_leaves_no_ledger_entry() -> None:
    w = make_world()
    path = add_skill(w)
    before = w.fs.files[path]
    plan = _plan(w)
    w.fs.broken.add("SKILL.md")
    done = commit(w.deps, plan, META)
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.IO_WRITE
    assert w.fs.files[path] == before
    assert w.ledger.rows == []


def test_a_failed_snapshot_changes_nothing() -> None:
    w = make_world()
    path = add_skill(w)
    before = w.fs.files[path]
    w.snapshots.fail = True
    assert isinstance(commit(w.deps, _plan(w), META), Err)
    assert w.fs.files[path] == before


def test_a_failed_restore_still_reports_the_write_error() -> None:
    w = make_world()
    add_skill(w)
    plan = _plan(w)
    w.fs.broken.add("SKILL.md")
    original = w.snapshots.restore

    def broken(snapshot: str, root: str) -> None:
        w.snapshots.fail = True
        original(snapshot, root)

    w.snapshots.restore = broken  # type: ignore[method-assign]  # force the second failure
    done = commit(w.deps, plan, META)
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.IO_WRITE


def test_a_ledger_that_cannot_be_written_is_an_error() -> None:
    w = make_world()
    add_skill(w)
    w.ledger.fail = True
    done = commit(w.deps, _plan(w), META)
    assert isinstance(done, Err)


def test_archive_moves_the_folder_and_records_it() -> None:
    w = make_world()
    add_skill(w)
    planned = prepare_archive(w.deps, PROJECT, "deploy")
    assert isinstance(planned, Ok)
    assert isinstance(commit(w.deps, planned.value, META), Ok)
    assert not w.fs.exists(f"{SKILLS}/deploy")
    assert w.fs.exists(f"{PROJECT}/.claude/skills-archive/2026-12-08/deploy/SKILL.md")
    assert w.ledger.rows[0]["moved"][0][0] == f"{SKILLS}/deploy"
