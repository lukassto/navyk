# SPDX-License-Identifier: MIT
from pathlib import Path

import pytest

from navyk.adapters.fs import LocalFileSystem
from navyk.ports.errors import PortError

FS = LocalFileSystem()


def test_write_read_append_and_list(tmp_path: Path) -> None:
    path = str(tmp_path / "a" / "b.txt")
    FS.write_text(path, "one\n", 0o644)
    FS.append_text(path, "two\n", 0o644)
    assert FS.read_text(path) == "one\ntwo\n"
    assert FS.exists(path)
    assert FS.is_file(path)
    assert FS.is_dir(str(tmp_path / "a"))
    assert FS.list_dir(str(tmp_path / "a")) == ["b.txt"]
    assert FS.list_dir(str(tmp_path / "none")) == []
    assert FS.walk_files(str(tmp_path)) == ["a/b.txt"]
    assert not list(tmp_path.rglob("*.navyk-tmp"))


def test_move_remove_modified_resolve(tmp_path: Path) -> None:
    source = tmp_path / "s" / "f.txt"
    FS.write_text(str(source), "x", 0o644)
    FS.move(str(tmp_path / "s"), str(tmp_path / "t" / "s"), 0o755)
    assert (tmp_path / "t" / "s" / "f.txt").is_file()
    FS.remove(str(tmp_path / "t" / "s" / "f.txt"))
    FS.remove(str(tmp_path / "t" / "s" / "f.txt"))
    assert FS.modified(str(tmp_path / "t" / "s" / "f.txt")) is None
    FS.write_text(str(source), "y", 0o644)
    assert FS.modified(str(source)) is not None
    assert FS.resolve(str(tmp_path / "x" / "..")) == str(tmp_path.resolve())


def test_copy_tree_skips_names_and_temp_dirs_are_removable(tmp_path: Path) -> None:
    FS.write_text(str(tmp_path / "src" / "SKILL.md"), "s", 0o644)
    FS.write_text(str(tmp_path / "src" / "evals" / "c.md"), "e", 0o644)
    FS.copy_tree(str(tmp_path / "src"), str(tmp_path / "dst"), ("evals",))
    assert FS.walk_files(str(tmp_path / "dst")) == ["SKILL.md"]
    temp = FS.make_temp_dir("navyk-test-")
    assert Path(temp).is_dir()
    FS.remove_tree(temp)
    assert not Path(temp).exists()


def test_os_errors_become_port_errors(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    for call in (
        lambda: FS.read_text(str(tmp_path / "missing")),
        lambda: FS.write_text(str(blocker / "child"), "x", 0o644),
        lambda: FS.append_text(str(blocker / "child"), "x", 0o644),
        lambda: FS.move(str(tmp_path / "missing"), str(tmp_path / "x"), 0o755),
        lambda: FS.copy_tree(str(tmp_path / "missing"), str(tmp_path / "x"), ()),
    ):
        with pytest.raises(PortError):
            call()
    directory = tmp_path / "dir"
    directory.mkdir()
    with pytest.raises(PortError):
        FS.remove(str(directory))


def test_read_lines_streams_and_wraps_errors(tmp_path: Path) -> None:
    path = str(tmp_path / "t.jsonl")
    FS.write_text(path, "one\ntwo\n", 0o644)
    assert list(FS.read_lines(path)) == ["one\n", "two\n"]
    with pytest.raises(PortError):
        list(FS.read_lines(str(tmp_path / "missing")))
