# SPDX-License-Identifier: MIT
"""Staged approval: hold, show, approve, reject, and the checks made again at approval time."""

from navyk.app import staging
from navyk.app.pipeline import Context, process
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.scenes import FACTS, add_skill, clean, proposal
from tests.fakes.world import PROJECT, World, make_world


def _staged(w: World, **kw: object) -> str:
    out = process(w.deps, proposal(**kw), Context(PROJECT, clean(), FACTS, ""))
    assert out.status == "staged"
    return out.staged_id


def _world() -> World:
    w = make_world("[policy]\napproval = 'on'\n")
    add_skill(w)
    return w


def test_staging_twice_is_one_item() -> None:
    w = _world()
    first = _staged(w)
    assert _staged(w) == first
    assert [i["id"] for i in staging.pending(w.deps)] == [first]


def test_show_prints_reasons_and_the_diff() -> None:
    w = _world()
    shown = staging.show(w.deps, _staged(w))
    assert isinstance(shown, Ok)
    assert "held because: approval" in shown.value
    assert "+1. Run the build with uv." in shown.value


def test_approve_applies_and_closes_the_item() -> None:
    w = _world()
    item = _staged(w)
    done = staging.approve(w.deps, item)
    assert isinstance(done, Ok)
    entry = next(e for e in w.ledger.rows if e["action"] == "patch")
    assert (entry["staged"], entry["approved_by"]) == (item, "owner")
    assert "with uv" in w.fs.files["/work/project/.claude/skills/deploy/SKILL.md"]
    assert staging.pending(w.deps) == []
    again = staging.approve(w.deps, item)
    assert isinstance(again, Err)
    assert again.failure.code is ErrorCode.STAGE_NOT_FOUND


def test_a_changed_skill_makes_the_item_stale() -> None:
    w = _world()
    item = _staged(w)
    path = "/work/project/.claude/skills/deploy/SKILL.md"
    w.fs.files[path] = w.fs.files[path].replace("1. Run the build.", "1. Something else.")
    done = staging.approve(w.deps, item)
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.STAGE_STALE


def test_hidden_characters_are_refused_again_at_approval() -> None:
    w = _world()
    item = _staged(w)
    meta_path = f"/state/navyk/staged/{item}/item.json"
    w.fs.files[meta_path] = w.fs.files[meta_path].replace("with uv", "with \\u202euv")
    done = staging.approve(w.deps, item)
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.SCAN_HIDDEN_CHARS


def test_reject_closes_without_writing() -> None:
    w = _world()
    item = _staged(w)
    assert staging.reject(w.deps, item) == Ok(None)
    assert staging.pending(w.deps) == []
    assert "with uv" not in w.fs.files["/work/project/.claude/skills/deploy/SKILL.md"]


def test_unknown_or_unsafe_ids() -> None:
    w = _world()
    for item in ("nope", "../x", ""):
        for call in (staging.show, staging.approve, staging.reject):
            result = call(w.deps, item)
            assert isinstance(result, Err)
            assert result.failure.code is ErrorCode.STAGE_NOT_FOUND


def test_an_item_with_a_broken_proposal_is_an_error() -> None:
    w = _world()
    item = _staged(w)
    meta_path = f"/state/navyk/staged/{item}/item.json"
    w.fs.files[meta_path] = w.fs.files[meta_path].replace('"kind": "patch"', '"kind": "bogus"')
    result = staging.approve(w.deps, item)
    assert isinstance(result, Err)
    assert result.failure.code is ErrorCode.PROPOSAL_INVALID
