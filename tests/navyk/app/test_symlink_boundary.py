# SPDX-License-Identifier: MIT
"""The write boundary on a real disk: a link inside a skill must not lead a write out of it."""

import dataclasses
import sys
from pathlib import Path

import pytest

from navyk.adapters.fs import LocalFileSystem
from navyk.app.skill_plan import prepare_skill
from navyk.core.codes import ErrorCode
from navyk.core.paths import state_paths
from navyk.core.result import Err, Ok
from tests.fakes.scenes import clean, proposal, skill_text
from tests.fakes.world import World, make_world

POSIX_ONLY = pytest.mark.skipif(sys.platform == "win32", reason="symbolic links need POSIX")


def _world(tmp_path: Path) -> tuple[World, str, Path]:
    w = make_world()
    deps = dataclasses.replace(
        w.deps,
        fs=LocalFileSystem(),
        paths=state_paths(str(tmp_path / "home"), str(tmp_path / "projects"), w.deps.settings),
    )
    project = tmp_path / "project"
    skill = project / ".claude" / "skills" / "deploy"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(skill_text("deploy"), encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    return dataclasses.replace(w, deps=deps), str(project), skill


def _plan(w: World, project: str, **kw: object) -> object:
    return prepare_skill(w.deps, project, proposal(**kw), clean())


@POSIX_ONLY
def test_a_support_folder_that_links_out_is_refused(tmp_path: Path) -> None:
    w, project, skill = _world(tmp_path)
    (skill / "references").symlink_to(tmp_path / "outside")
    refused = _plan(w, project, kind="write_file", file="references/new.md", text="x")
    assert isinstance(refused, Err)
    assert refused.failure.code is ErrorCode.SKILL_PATH


@POSIX_ONLY
def test_a_support_file_that_links_out_is_refused_for_patches(tmp_path: Path) -> None:
    w, project, skill = _world(tmp_path)
    (tmp_path / "outside" / "a.md").write_text("old", encoding="utf-8")
    (skill / "references").mkdir()
    (skill / "references" / "a.md").symlink_to(tmp_path / "outside" / "a.md")
    refused = _plan(w, project, file="references/a.md", old="old", new="new")
    assert isinstance(refused, Err)
    assert refused.failure.code is ErrorCode.SKILL_PATH


@POSIX_ONLY
def test_plain_files_inside_the_skill_still_work(tmp_path: Path) -> None:
    w, project, skill = _world(tmp_path)
    (skill / "references").mkdir()
    assert isinstance(_plan(w, project, kind="write_file", file="references/new.md", text="x"), Ok)
    assert isinstance(_plan(w, project), Ok)


@POSIX_ONLY
def test_a_link_to_a_folder_inside_the_skill_is_allowed(tmp_path: Path) -> None:
    w, project, skill = _world(tmp_path)
    (skill / "assets").mkdir()
    (skill / "references").symlink_to(skill / "assets")
    assert isinstance(_plan(w, project, kind="write_file", file="references/new.md", text="x"), Ok)
