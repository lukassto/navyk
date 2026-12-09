# SPDX-License-Identifier: MIT
"""The drafts folder stays out of any .claude folder, where Claude Code denies every write."""

from dataclasses import replace

from navyk.app import doctor, housekeeping
from navyk.app.config import DEFAULTS, MESSAGES, load_config
from navyk.app.prompts import allowed_tools
from navyk.core.paths import has_component
from navyk.core.result import Ok
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.small import FakeEnvironment
from tests.fakes.world import PLUGIN, make_world


def _fs(user: str | None = None, home: str = "/home/owner/.claude/navyk") -> MemoryFileSystem:
    fs = MemoryFileSystem()
    fs.write_text(f"/plugin/{DEFAULTS}", (PLUGIN / DEFAULTS).read_text(encoding="utf-8"))
    fs.write_text(f"/plugin/{MESSAGES}", (PLUGIN / MESSAGES).read_text(encoding="utf-8"))
    if user is not None:
        fs.write_text(f"{home}/config.toml", user)
    return fs


def _drafts(user: str | None = None, env: dict[str, str] | None = None) -> str:
    home = (env or {}).get("NAVYK_HOME", "/home/owner/.claude/navyk")
    loaded = load_config(_fs(user, home), FakeEnvironment(env), "/plugin")
    assert isinstance(loaded, Ok)
    return loaded.value.paths.drafts


def test_the_default_is_outside_the_claude_folder() -> None:
    path = _drafts()
    assert path == "/home/owner/.local/state/navyk/drafts"
    assert not has_component(path, ".claude")


def test_xdg_state_home_is_honoured() -> None:
    assert _drafts(env={"XDG_STATE_HOME": "/x/state"}) == "/x/state/navyk/drafts"
    assert _drafts(env={"XDG_STATE_HOME": "relative"}) == "/home/owner/.local/state/navyk/drafts"


def test_an_explicit_navyk_home_keeps_the_drafts_below_it() -> None:
    assert _drafts(env={"NAVYK_HOME": "/data/h", "XDG_STATE_HOME": "/x"}) == "/data/h/drafts"


def test_the_configured_root_wins_and_may_be_home_relative() -> None:
    assert _drafts('[paths]\ndrafts_root = "/srv/d"\n') == "/srv/d"
    assert _drafts('[paths]\ndrafts_root = "~/scratch/d"\n') == "/home/owner/scratch/d"
    root = '[paths]\ndrafts_root = "/srv/d"\n'
    assert _drafts(root, {"NAVYK_HOME": "/data/h"}) == "/srv/d"


def test_symbolic_links_are_followed_so_the_rule_matches_the_real_path() -> None:
    fs = _fs('[paths]\ndrafts_root = "/var/d"\n')
    fs.links["/var/d"] = "/private/var/d"
    loaded = load_config(fs, FakeEnvironment(), "/plugin")
    assert isinstance(loaded, Ok)
    assert loaded.value.paths.drafts == "/private/var/d"
    deps = replace(make_world().deps, paths=loaded.value.paths)
    assert allowed_tools(deps, "/private/var/d/s1")[-1] == "Edit(//private/var/d/s1/**)"


def test_doctor_prints_the_drafts_folder() -> None:
    w = make_world()
    assert f"drafts folder: {w.deps.paths.drafts}" in doctor.report(w.deps)


def test_doctor_fails_the_line_when_the_drafts_are_below_a_claude_folder() -> None:
    w = make_world()
    paths = replace(w.deps.paths, drafts="/home/owner/.claude/navyk/drafts")
    text = doctor.report(replace(w.deps, paths=paths))
    assert "E_DRAFTS_IN_CLAUDE" in text
    assert "/home/owner/.claude/navyk/drafts" in text
    assert "paths.drafts_root" in text


def test_housekeeping_removes_the_old_drafts_folder_only_when_it_is_not_in_use() -> None:
    w = make_world()
    old = f"{w.deps.paths.home}/drafts/s1/a.json"
    w.fs.write_text(old, "{}")
    paths = replace(w.deps.paths, drafts="/home/owner/.local/state/navyk/drafts")
    housekeeping.run(w.deps)  # the drafts are still below the home: kept
    assert w.fs.is_file(old)
    housekeeping.run(replace(w.deps, paths=paths))
    assert not w.fs.is_file(old)
