# SPDX-License-Identifier: MIT
"""A drafts folder below .claude is never used, and a denial it caused does not hold sessions."""

from dataclasses import replace

from navyk.app import doctor, drafts_where, queueing
from navyk.app.config import DEFAULTS, MESSAGES, Loaded, load_config
from navyk.app.review import run_review
from navyk.core.codes import ErrorCode
from navyk.core.paths import has_component
from navyk.core.result import Err, Ok, Result
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.scenes import queue_session
from tests.fakes.small import FakeEnvironment
from tests.fakes.world import PLUGIN, World, make_world

STAGING = "/home/owner/.claude/navyk-staging"
GOOD = "/home/owner/.local/state/navyk/drafts"


def _load(user: str | None = None, env: dict[str, str] | None = None) -> Result[Loaded]:
    fs = MemoryFileSystem()
    fs.write_text(f"/plugin/{DEFAULTS}", (PLUGIN / DEFAULTS).read_text(encoding="utf-8"))
    fs.write_text(f"/plugin/{MESSAGES}", (PLUGIN / MESSAGES).read_text(encoding="utf-8"))
    home = (env or {}).get("NAVYK_HOME", "/home/owner/.claude/navyk")
    if user is not None:
        fs.write_text(f"{home}/config.toml", user)
    return load_config(fs, FakeEnvironment(env), "/plugin")


def _drafts(env: dict[str, str]) -> str:
    loaded = _load(env=env)
    assert isinstance(loaded, Ok)
    return loaded.value.paths.drafts


def test_a_navyk_home_below_claude_moves_the_drafts_to_the_state_folder() -> None:
    assert _drafts({"NAVYK_HOME": STAGING}) == GOOD
    env = {"NAVYK_HOME": STAGING, "XDG_STATE_HOME": "/x/state"}
    assert _drafts(env) == "/x/state/navyk/drafts"
    assert _drafts({"NAVYK_HOME": "/data/.claude/deep/h"}) == GOOD


def test_a_navyk_home_outside_claude_keeps_the_drafts_below_it() -> None:
    home = "/home/owner/navyk-staging/home"
    assert _drafts({"NAVYK_HOME": home}) == f"{home}/drafts"


def test_a_configured_drafts_root_below_claude_is_refused_naming_the_key() -> None:
    for root in ("/home/owner/.claude/d", "~/.claude/navyk/drafts"):
        loaded = _load(f'[paths]\ndrafts_root = "{root}"\n')
        assert isinstance(loaded, Err), root
        assert loaded.failure.code is ErrorCode.CONFIG_INVALID
        assert "paths.drafts_root" in loaded.failure.params["detail"]


def test_doctor_and_setup_warn_when_the_state_folder_is_below_claude() -> None:
    w = make_world()
    deps = replace(w.deps, paths=replace(w.deps.paths, home=STAGING, drafts=GOOD))
    lines = drafts_where.lines(deps)
    assert lines[0] == f"drafts folder: {GOOD}"
    assert len(lines) == 2
    assert STAGING in lines[1]
    assert GOOD in lines[1]
    assert "warning" in lines[1]
    assert lines[1] in doctor.report(deps)
    assert len(drafts_where.lines(w.deps)) == 1


def _deny(w: World) -> None:
    queue_session(w)
    w.reviewer.stdout = 'The Write tool was denied ("don\'t ask" mode).'
    w.reviewer.returncode = 0
    assert isinstance(run_review(w.deps, "s1"), Err)


def test_a_denial_stores_the_drafts_folder_it_happened_with() -> None:
    w = make_world()
    _deny(w)
    row = queueing.find(w.deps, "s1")
    assert row is not None
    assert (row.defer_reason, row.defer_drafts) == ("denied", w.deps.paths.drafts)
    assert queueing.next_pending(w.deps) is None


def test_a_denial_is_released_when_the_drafts_folder_changed() -> None:
    w = make_world()
    bad = replace(w.deps, paths=replace(w.deps.paths, drafts="/home/owner/.claude/navyk/drafts"))
    _deny(replace(w, deps=bad))
    assert queueing.next_pending(bad) is None  # still below .claude: no point to try again
    assert queueing.next_pending(w.deps) is not None
    row = queueing.find(w.deps, "s1")
    assert row is not None
    assert (row.retry_after, row.defer_reason, row.deferred) == ("", "", 0)
    assert not has_component(w.deps.paths.drafts, ".claude")


def test_a_denial_at_the_same_valid_folder_keeps_its_wait() -> None:
    w = make_world()
    _deny(w)
    w.clock.advance(minutes=1)
    assert queueing.next_pending(w.deps) is None
    row = queueing.find(w.deps, "s1")
    assert row is not None
    assert row.retry_after > w.deps.now_iso()


def test_a_limit_deferral_keeps_its_wait_when_the_folder_changed() -> None:
    w = make_world()
    queue_session(w)
    w.reviewer.stdout = "usage limit reached"
    w.reviewer.returncode = 1
    assert isinstance(run_review(w.deps, "s1"), Err)
    moved = replace(w.deps, paths=replace(w.deps.paths, drafts="/elsewhere/drafts"))
    assert queueing.next_pending(moved) is None
    row = queueing.find(moved, "s1")
    assert row is not None
    assert (row.defer_reason, bool(row.retry_after)) == ("limit", True)
