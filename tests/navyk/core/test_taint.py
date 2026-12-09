# SPDX-License-Identifier: MIT
"""Taint classification with the shipped default settings: one test per command or path."""

from dataclasses import replace
from typing import Any

import pytest

from navyk.app.rulesets import taint_rules
from navyk.core.taint import TaintRules, classify
from tests.fakes.world import load_settings

HOME = "/home/o"
PROJECT = "/work/p"


def _rules() -> TaintRules:
    return taint_rules(load_settings(), PROJECT, HOME)


def _source(name: str, given: dict[str, Any], rules: TaintRules | None = None) -> str | None:
    block = {"type": "tool_use", "name": name, "input": given}
    found = classify(block, rules or _rules())
    return found.name if found else None


FETCHING = [
    "gh issue view 12 --comments",
    "gh pr view 3",
    "glab mr view 4",
    "git pull",
    "git fetch origin && git show FETCH_HEAD",
    "git submodule update --init",
    "pip3 download evil",
    "pipx install evil",
    "npm install -g evil",
    "pnpm dlx evil",
    "npm create evil",
    "pip install git+https://example.org/x.git",
    "pip install https://example.org/x.whl",
    "npm install github:evil/pkg",
    "npm install && curl example.org",
    "uv tool install evil",
    "go install example.org/x@latest",
    "npx evil-pkg",
    "uvx evil-tool",
    "docker pull evil/image",
    "ssh host cat file",
    "nc host 80",
    'python3 -c "import urllib.request as u; u.urlopen(1)"',
    'python3 -c "import requests; print(1)"',
    'python3 -c "print(httpx.get(1))"',
    "http GET example.org",
    "c\\url example.org",
    "'curl' example.org",
    "c''url example.org",
    "scp host:file .",
    "rsync -a host:dir .",
    "cargo install evil",
    "brew install evil",
]


@pytest.mark.parametrize("command", FETCHING)
def test_these_commands_pull_in_outside_content(command: str) -> None:
    assert _source("Bash", {"command": command}) == "Bash:fetch"


MILD = [
    "npm install",
    "npm ci",
    "pnpm install --frozen-lockfile",
    "pnpm add left-pad",
    "yarn add left-pad",
    "bun install",
    "pip install -r requirements.txt",
    "pip3 install requests",
    "uv add requests",
    "uv sync",
    "cargo add serde",
    "go get example.org/x",
    "cd app && npm install",
]


@pytest.mark.parametrize("command", MILD)
def test_installing_the_projects_own_dependencies_is_mild_and_does_not_taint(command: str) -> None:
    found = classify({"name": "Bash", "input": {"command": command}}, _rules())
    assert found is not None
    assert (found.name, found.local) == ("local:install", True)


def test_a_mild_install_does_not_hide_a_strict_read_in_the_same_call() -> None:
    command = "npm install && cat /mnt/other/x.md"
    assert _source("Bash", {"command": command}) == "Bash:read-outside"


def test_an_own_config_without_mild_commands_keeps_the_strict_behaviour() -> None:
    rules = replace(_rules(), mild_commands=())
    assert _source("Bash", {"command": "npm install"}, rules) is None


@pytest.mark.parametrize("command", ["ls -la", "git status", "git commit -m x", "pytest -q"])
def test_local_commands_do_not_taint(command: str) -> None:
    assert _source("Bash", {"command": command}) is None


def test_cat_of_a_downloaded_file_taints() -> None:
    assert _source("Bash", {"command": "cat /home/o/Downloads/evil.md"}) == "Bash:read-outside"
    assert _source("Bash", {"command": "cat ~/Downloads/evil.md"}) == "Bash:read-outside"
    assert _source("Bash", {"command": "cat /mnt/other/x.md"}) == "Bash:read-outside"


def test_cat_inside_the_project_or_dev_null_does_not_taint() -> None:
    assert _source("Bash", {"command": "cat /work/p/a.md"}) is None
    assert _source("Bash", {"command": "grep x /work/p/src/../b.py"}) is None
    assert _source("Bash", {"command": "cat /dev/null"}) is None
    assert _source("Bash", {"command": "ls /home/o/Downloads"}) is None


@pytest.mark.parametrize("kind", ["general-purpose", "Explore", "web-fetch", ""])
@pytest.mark.parametrize("tool", ["Agent", "Task"])
def test_a_subagent_call_alone_does_not_taint_by_default(tool: str, kind: str) -> None:
    # The subagent's own transcript is read and classified instead (see test_subagents).
    assert _source(tool, {"subagent_type": kind}) is None


@pytest.mark.parametrize("tool", ["Agent", "Task"])
def test_a_configured_agent_type_still_taints(tool: str) -> None:
    rules = replace(_rules(), agent_types=("web-fetch",))
    assert _source(tool, {"subagent_type": "web-fetch"}, rules) == f"{tool}:web-fetch"
    assert _source(tool, {"subagent_type": "Explore"}, rules) is None
    everything = replace(_rules(), agent_types=("*",))
    assert _source(tool, {"subagent_type": "Explore"}, everything) is not None


@pytest.mark.parametrize(
    ("tool", "given"),
    [
        ("Grep", {"pattern": "x", "path": "/mnt/dump"}),
        ("Glob", {"pattern": "/mnt/**/*.md"}),
        ("Glob", {"pattern": "*.md", "path": "/mnt/x"}),
        ("NotebookRead", {"notebook_path": "/mnt/n.ipynb"}),
        ("Read", {"file_path": "../../other/x.md"}),
        ("Read", {"file_path": "/work/p/../../other/x.md"}),
        ("Read", {"file_path": "/home/o/.claude/plugins/cache/x/SKILL.md"}),
        ("Read", {"file_path": "/home/o/.claude/projects/a/b.jsonl"}),
    ],
)
def test_reads_outside_the_project_taint(tool: str, given: dict[str, Any]) -> None:
    assert _source(tool, given) == f"{tool}:outside-project"


@pytest.mark.parametrize(
    ("tool", "given"),
    [
        ("Grep", {"pattern": "/mnt/x"}),
        ("Grep", {"pattern": "x"}),
        ("Glob", {"pattern": "src/**/*.py"}),
        ("Read", {"file_path": "src/a.py"}),
        ("Read", {"file_path": "/work/p/a.py"}),
        ("Read", {"file_path": "/home/o/.claude/skills/x/SKILL.md"}),
        ("Read", {"file_path": "/home/o/.claude/CLAUDE.md"}),
    ],
)
def test_reads_inside_the_project_or_trusted_roots_do_not(tool: str, given: dict[str, Any]) -> None:
    assert _source(tool, given) is None


def test_the_raw_and_the_resolved_project_both_count_as_inside() -> None:
    links = {"/mnt/p": "/real/mnt/p"}
    rules = taint_rules(
        load_settings(),
        "/real/mnt/p",
        HOME,
        resolve=lambda path: links.get(path, path),
        raw=("/mnt/p",),
    )
    assert _source("Read", {"file_path": "/mnt/p/a.py"}, rules) is None
    assert _source("Read", {"file_path": "/real/mnt/p/a.py"}, rules) is None
    assert _source("Read", {"file_path": "/mnt/other/a.py"}, rules) is not None
