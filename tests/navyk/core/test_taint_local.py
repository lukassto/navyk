# SPDX-License-Identifier: MIT
"""The two taint tiers: local files near the project are recorded, everything else taints."""

# ruff: noqa: S108 (the paths are fake strings the classifier reads, nothing is created in /tmp)

from typing import Any

import pytest

from navyk.app.rulesets import taint_rules
from navyk.core.codes import ErrorCode
from navyk.core.result import Err
from navyk.core.scope import scope_roots
from navyk.core.settings import merge_settings
from navyk.core.taint import TaintRules, classify
from tests.fakes.world import PLUGIN, load_settings

HOME = "/home/o"
PROJECT = "/home/o/ws/snippets/app"
SCOPE = "/home/o/ws/snippets"


def _rules(
    toml: str | None = None, links: dict[str, str] | None = None, project: str = PROJECT
) -> TaintRules:
    table = links or {}

    def resolve(path: str) -> str:
        return table.get(path, path)

    return taint_rules(load_settings(toml), project, HOME, resolve=resolve)


def _name(tool: str, given: dict[str, Any], rules: TaintRules | None = None) -> str | None:
    found = classify({"type": "tool_use", "name": tool, "input": given}, rules or _rules())
    return found.name if found else None


def _read(path: str, rules: TaintRules | None = None) -> str | None:
    return _name("Read", {"file_path": path}, rules)


def test_a_sibling_project_is_a_mild_source() -> None:
    assert _read(f"{SCOPE}/other/notes.md") == "local:Read"
    assert _name("Grep", {"pattern": "x", "path": f"{SCOPE}/other"}) == "local:Grep"
    assert _name("Glob", {"pattern": f"{SCOPE}/other/**/*.md"}) == "local:Glob"
    assert _name("Bash", {"command": f"cat {SCOPE}/other/a.md"}) == "local:Bash"
    assert _name("Bash", {"command": "cat ../other/a.md"}) == "local:Bash"


def test_the_scope_root_itself_and_a_trailing_slash_are_local() -> None:
    assert _read(SCOPE) == "local:Read"
    assert _read(f"{SCOPE}/") == "local:Read"
    assert _name("Grep", {"pattern": "x", "path": f"{SCOPE}/"}) == "local:Grep"


def test_inside_the_project_is_not_a_source_at_all() -> None:
    assert _read(f"{PROJECT}/a.py") is None
    assert _read("src/a.py") is None
    assert _name("Bash", {"command": f"cat {PROJECT}/a.py"}) is None


@pytest.mark.parametrize(
    "path",
    [
        "/home/o/Downloads/x.md",
        "/tmp/x.md",
        "/private/tmp/x.md",
        "/var/folders/ab/T/x.md",
        "/home/o/.claude/plugins/cache/x.md",
        "/home/o/.claude/projects/p/s.jsonl",
        "/etc/hosts",
        "/home/o/other-place/x.md",
    ],
)
def test_downloads_temp_folders_and_unrelated_paths_are_strict(path: str) -> None:
    assert _read(path) == "Read:outside-project"
    assert _name("Bash", {"command": f"cat {path}"}) == "Bash:read-outside"


def test_a_never_local_folder_stays_strict_inside_the_scope() -> None:
    rules = _rules('[taint]\nnever_local = ["~/ws/snippets/vendor"]\n')
    assert _read(f"{SCOPE}/vendor/x.md", rules) == "Read:outside-project"
    assert _read(f"{SCOPE}/other/x.md", rules) == "local:Read"
    assert _read("~/Downloads/x.md", rules) == "Read:outside-project"


def test_the_project_wins_over_a_never_local_folder() -> None:
    rules = _rules(project="/tmp/job/app")
    assert _read("/tmp/job/app/a.py", rules) is None
    assert _read("/tmp/job/other/a.py", rules) == "Read:outside-project"


def test_dot_dot_cannot_escape_the_scope() -> None:
    assert _read(f"{SCOPE}/other/../../../etc/hosts") == "Read:outside-project"
    assert _read(f"{SCOPE}/other/../sib/a.md") == "local:Read"
    assert _read("../../../x.md") == "Read:outside-project"


def test_a_symlink_out_of_the_scope_is_strict() -> None:
    link = f"{SCOPE}/other/link.md"
    rules = _rules(links={link: "/etc/secret.md"})
    assert _read(link, rules) == "Read:outside-project"
    into_tmp = _rules(links={link: "/private/tmp/x.md"})
    assert _read(link, into_tmp) == "Read:outside-project"
    inside = _rules(links={link: f"{SCOPE}/third/a.md"})
    assert _read(link, inside) == "local:Read"


def test_a_symlink_that_points_into_the_project_is_inside() -> None:
    link = f"{SCOPE}/other/link.md"
    assert _read(link, _rules(links={link: f"{PROJECT}/a.md"})) is None


def test_tilde_goes_through_the_environment_home() -> None:
    assert _read("~/ws/snippets/other/a.md") == "local:Read"
    assert _read("~/Downloads/a.md") == "Read:outside-project"
    assert _name("Bash", {"command": "cat ~/ws/snippets/other/a.md"}) == "local:Bash"
    assert _name("Bash", {"command": "cat ~/Downloads/a.md"}) == "Bash:read-outside"


def test_a_strict_path_wins_over_a_mild_one_in_the_same_call() -> None:
    both = f"cat {SCOPE}/other/a.md /tmp/b.md"
    assert _name("Bash", {"command": both}) == "Bash:read-outside"


def test_a_fetch_is_strict_whatever_else_it_reads() -> None:
    assert _name("Bash", {"command": f"curl x > {SCOPE}/other/a.md"}) == "Bash:fetch"


def test_local_scope_project_is_the_old_behaviour() -> None:
    rules = _rules('[taint]\nlocal_scope = "project"\n')
    assert _read(f"{SCOPE}/other/a.md", rules) == "Read:outside-project"


def test_local_scope_none_ignores_even_the_extra_roots() -> None:
    rules = _rules('[taint]\nlocal_scope = "none"\nlocal_roots = ["~/notes"]\n')
    assert _read("~/notes/a.md", rules) == "Read:outside-project"
    assert _read(f"{SCOPE}/other/a.md", rules) == "Read:outside-project"


def test_extra_local_roots_add_to_the_scope() -> None:
    rules = _rules('[taint]\nlocal_roots = ["~/notes", "/data/shared"]\n')
    assert _read("~/notes/a.md", rules) == "local:Read"
    assert _read("/data/shared/a.md", rules) == "local:Read"
    only = _rules('[taint]\nlocal_scope = "project"\nlocal_roots = ["~/notes"]\n')
    assert _read("~/notes/a.md", only) == "local:Read"
    assert _read(f"{SCOPE}/other/a.md", only) == "Read:outside-project"


def test_a_parent_that_is_the_root_or_the_home_falls_back_to_the_project() -> None:
    assert scope_roots("parent", "/app", ["/home/o"], []) == ()
    assert scope_roots("parent", "/home/o/app", ["/home/o"], []) == ()
    assert scope_roots("parent", "/home/o", ["/home/o"], []) == ()
    assert scope_roots("parent", "/home/o/ws/app", ["/home/o"], ["/x"]) == ("/home/o/ws", "/x")
    rules = _rules(project="/home/o/app")
    assert _read("/home/o/other/a.md", rules) == "Read:outside-project"


def test_the_scope_follows_the_resolved_project() -> None:
    rules = _rules(project="/real/ws/app")
    assert _read("/real/ws/other/a.md", rules) == "local:Read"


def test_an_unknown_local_scope_is_a_config_error() -> None:
    text = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")
    refused = merge_settings(text, '[taint]\nlocal_scope = "everywhere"\n')
    assert isinstance(refused, Err)
    assert refused.failure.code is ErrorCode.CONFIG_INVALID


@pytest.mark.parametrize("key", ["local_roots", "never_local"])
def test_a_relative_folder_in_the_lists_is_a_config_error(key: str) -> None:
    text = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")
    refused = merge_settings(text, f'[taint]\n{key} = ["notes"]\n')
    assert isinstance(refused, Err)
    assert refused.failure.code is ErrorCode.CONFIG_INVALID
