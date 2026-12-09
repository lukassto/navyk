# SPDX-License-Identifier: MIT
"""`navyk apply` runs one at a time per session and says when it refused everything."""

import json

from navyk.app import lock, seen
from navyk.app.apply_by_hand import all_refused, apply_by_hand
from navyk.app.seen import shown_skills
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.scenes import add_skill, queue_session
from tests.fakes.world import PROJECT, World, make_world
from tests.navyk.app.test_review import PATCH


def _ready(w: World, document: object = PATCH) -> None:
    add_skill(w)
    queue_session(w)
    w.fs.write_text("/state/navyk/drafts/s1/01.json", json.dumps(document))
    seen.save(w.deps, "s1", dict(shown_skills(w.deps, PROJECT).seals or {}))


def test_a_run_while_another_holds_the_lock_applies_nothing() -> None:
    w = make_world()
    _ready(w)
    taken = lock.acquire(w.deps, "apply s1")
    assert isinstance(taken, Ok)
    done = apply_by_hand(w.deps, "s1")
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.APPLY_BUSY
    assert w.ledger.rows == []
    lock.release(w.deps, taken.value)


def test_the_second_run_after_the_first_reports_it_and_writes_nothing() -> None:
    w = make_world()
    _ready(w)
    first = apply_by_hand(w.deps, "s1")
    assert isinstance(first, Ok)
    assert len(w.ledger.rows) == 1
    second = apply_by_hand(w.deps, "s1")
    assert isinstance(second, Err)
    assert second.failure.code is ErrorCode.APPLY_BUSY
    assert len(w.ledger.rows) == 1
    assert not w.fs.exists(w.deps.paths.lock)  # the lock is released after both runs


def test_all_refused_is_true_only_when_every_draft_was_refused() -> None:
    refused = make_world()
    _ready(refused, {**PATCH, "skill": "ghost"})
    done = apply_by_hand(refused.deps, "s1")
    assert isinstance(done, Ok)
    assert all_refused(done)
    applied = make_world()
    _ready(applied)
    done = apply_by_hand(applied.deps, "s1")
    assert isinstance(done, Ok)
    assert not all_refused(done)


def test_no_drafts_is_not_a_refusal() -> None:
    w = make_world()
    add_skill(w)
    queue_session(w)
    done = apply_by_hand(w.deps, "s1")
    assert isinstance(done, Ok)
    assert not all_refused(done)
