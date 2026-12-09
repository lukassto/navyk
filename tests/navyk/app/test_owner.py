# SPDX-License-Identifier: MIT
"""The owner proof: a code the model never receives, kept only as a hash."""

import json

from navyk.app import notice, owner
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.world import PROJECT, World, make_world


def _issue(w: World) -> str:
    issued = owner.issue(w.deps)
    assert isinstance(issued, Ok)
    assert issued.value is not None
    return issued.value


def _refused(w: World, code: str | None) -> None:
    done = owner.require(w.deps, code)
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.OWNER_REQUIRED


def test_an_issued_code_is_accepted_and_stored_only_as_a_hash() -> None:
    w = make_world()
    code = _issue(w)
    assert isinstance(owner.require(w.deps, code), Ok)
    stored = w.fs.read_text(w.deps.paths.owner_codes)
    assert code not in stored
    assert len(json.loads(stored)) == 1


def test_no_code_and_a_wrong_code_are_refused() -> None:
    w = make_world()
    _issue(w)
    _refused(w, None)
    _refused(w, "")
    _refused(w, "0" * 16)


def test_with_no_code_ever_issued_everything_is_refused() -> None:
    _refused(make_world(), "anything")


def test_a_code_expires_on_the_fake_clock() -> None:
    w = make_world("[approval]\ncode_minutes = 10\n")
    code = _issue(w)
    w.clock.advance(minutes=9)
    assert isinstance(owner.require(w.deps, code), Ok)
    w.clock.advance(minutes=2)
    _refused(w, code)


def test_expired_codes_are_dropped_and_the_newest_are_kept() -> None:
    w = make_world("[approval]\ncode_minutes = 10\ncodes_max = 2\n")
    old = _issue(w)
    w.clock.advance(minutes=30)
    codes = [_issue(w), _issue(w), _issue(w)]
    _refused(w, old)
    _refused(w, codes[0])
    assert isinstance(owner.require(w.deps, codes[1]), Ok)
    assert isinstance(owner.require(w.deps, codes[2]), Ok)
    assert owner.valid_count(w.deps) == 2


def test_a_damaged_code_file_refuses_and_is_replaced_on_the_next_issue() -> None:
    w = make_world()
    w.fs.write_text(w.deps.paths.owner_codes, "{not json")
    _refused(w, "x")
    assert owner.valid_count(w.deps) == 0
    assert isinstance(owner.require(w.deps, _issue(w)), Ok)


def test_turned_off_nothing_is_issued_and_nothing_is_required() -> None:
    w = make_world("[approval]\nrequire_owner = false\n")
    assert owner.issue(w.deps) == Ok(None)
    assert isinstance(owner.require(w.deps, None), Ok)
    assert not w.fs.exists(w.deps.paths.owner_codes)


def test_the_code_reaches_the_person_only_and_not_a_compaction() -> None:
    w = make_world()
    out = notice.session_start(w.deps, {"source": "startup", "cwd": PROJECT})
    shown = str(out["systemMessage"])
    code = shown.split("code ")[1].split(maxsplit=1)[0]
    assert code not in json.dumps(out["hookSpecificOutput"])
    assert isinstance(owner.require(w.deps, code), Ok)
    resumed = notice.session_start(w.deps, {"source": "resume", "cwd": PROJECT})
    assert "code " in str(resumed["systemMessage"])
    compacted = notice.session_start(w.deps, {"source": "compact", "cwd": PROJECT})
    assert "systemMessage" not in compacted
