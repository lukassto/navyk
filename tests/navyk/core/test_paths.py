# SPDX-License-Identifier: MIT
from navyk.core.paths import join, parent, project_paths, safe_relative, slug, state_paths, within
from tests.fakes.world import load_settings


def test_within() -> None:
    assert within("/a/b", "/a/b")
    assert within("/a/b", "/a/b/c/../d")
    assert not within("/a/b", "/a/bc")
    assert not within("/a/b", "/a/b/../c")


def test_safe_relative() -> None:
    assert safe_relative("references/x.md")
    for bad in ("", "/etc/passwd", "../x", "a/../../x", "."):
        assert not safe_relative(bad)


def test_slug_matches_claude_code() -> None:
    assert slug("/Users/a.b/work") == "-Users-a-b-work"


def test_state_and_project_paths() -> None:
    s = load_settings()
    state = state_paths("/h", "/projects", s)
    assert state.ledger == "/h/ledger.jsonl"
    assert state.projects == "/projects"
    project = project_paths("/p", s)
    assert project.skill("x") == "/p/.claude/skills/x"
    assert project.archive == "/p/.claude/skills-archive"
    assert join("/a", "b") == "/a/b"
    assert parent("/a/b/") == "/a"
