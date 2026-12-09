# SPDX-License-Identifier: MIT
from pathlib import Path

from navyk.app.config import (
    DEFAULTS,
    MESSAGES,
    PYTHON_FLOOR,
    load_catalog,
    load_config,
    load_floor,
)
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.small import FakeEnvironment
from tests.fakes.world import PLUGIN


def _fs(user: str | None = None, home: str = "/home/owner/.claude/navyk") -> MemoryFileSystem:
    fs = MemoryFileSystem()
    fs.write_text(f"/plugin/{DEFAULTS}", (PLUGIN / DEFAULTS).read_text(encoding="utf-8"))
    fs.write_text(f"/plugin/{MESSAGES}", (PLUGIN / MESSAGES).read_text(encoding="utf-8"))
    if user is not None:
        fs.write_text(f"{home}/config.toml", user)
    return fs


def test_defaults_apply_without_a_config_file() -> None:
    loaded = load_config(_fs(), FakeEnvironment(), "/plugin")
    assert isinstance(loaded, Ok)
    assert loaded.value.paths.home == "/home/owner/.claude/navyk"
    assert loaded.value.paths.projects == "/home/owner/.claude/projects"
    assert loaded.value.settings.number("review.min_tool_calls") == 10


def test_navyk_home_relocates_everything() -> None:
    env = FakeEnvironment({"NAVYK_HOME": "/data/h"})
    loaded = load_config(_fs("[review]\nmin_tool_calls = 4\n", "/data/h"), env, "/plugin")
    assert isinstance(loaded, Ok)
    assert loaded.value.paths.home == "/data/h"
    assert loaded.value.paths.projects == "/data/h/projects"
    assert loaded.value.settings.number("review.min_tool_calls") == 4


def test_the_projects_folder_can_be_set_on_its_own() -> None:
    env = FakeEnvironment({"NAVYK_HOME": "/data/h", "NAVYK_PROJECTS_DIR": "/data/projects"})
    loaded = load_config(_fs(), env, "/plugin")
    assert isinstance(loaded, Ok)
    assert loaded.value.paths.projects == "/data/projects"


def test_a_broken_user_config_is_an_error_code() -> None:
    loaded = load_config(_fs("[review]\nbogus = 1\n"), FakeEnvironment(), "/plugin")
    assert isinstance(loaded, Err)
    assert loaded.failure.code is ErrorCode.CONFIG_INVALID


def test_missing_plugin_files_are_read_errors() -> None:
    assert isinstance(load_config(MemoryFileSystem(), FakeEnvironment(), "/plugin"), Err)
    assert isinstance(load_catalog(MemoryFileSystem(), "/plugin"), Err)


def test_a_broken_catalog_or_defaults_file_is_a_config_error() -> None:
    fs = _fs()
    fs.write_text(f"/plugin/{MESSAGES}", "[x")
    assert isinstance(load_catalog(fs, "/plugin"), Err)
    fs.write_text(f"/plugin/{DEFAULTS}", "[x")
    assert isinstance(load_config(fs, FakeEnvironment(), "/plugin"), Err)


def test_the_catalog_loads() -> None:
    loaded = load_catalog(_fs(), "/plugin")
    assert isinstance(loaded, Ok)
    assert loaded.value.msg("doctor.on") == "on"
    assert Path(PLUGIN / MESSAGES).is_file()


def test_the_python_floor_is_read_from_the_shared_file() -> None:
    fs = _fs()
    fs.write_text(f"/plugin/{PYTHON_FLOOR}", (PLUGIN / PYTHON_FLOOR).read_text(encoding="utf-8"))
    assert load_floor(fs, "/plugin") == Ok((3, 12))
    assert isinstance(load_floor(MemoryFileSystem(), "/plugin"), Err)
    fs.write_text(f"/plugin/{PYTHON_FLOOR}", "newer\n")
    broken = load_floor(fs, "/plugin")
    assert isinstance(broken, Err)
    assert broken.failure.code is ErrorCode.CONFIG_INVALID


def test_a_pattern_that_does_not_compile_fails_at_load() -> None:
    for toml in (
        "[taint]\nfetch_commands = ['(']\n",
        "[scan]\ninjection_patterns = ['(']\n",
        "[recall]\nredact_patterns = ['(']\n",
    ):
        loaded = load_config(_fs(toml), FakeEnvironment(), "/plugin")
        assert isinstance(loaded, Err)
        assert loaded.failure.code is ErrorCode.CONFIG_INVALID
