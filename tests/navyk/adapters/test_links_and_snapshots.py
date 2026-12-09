# SPDX-License-Identifier: MIT
"""Snapshots never replace each other, and links inside a skill are neither stored nor followed."""

import sys
from pathlib import Path

import pytest

from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.snapshots import TarSnapshotStore

FS = LocalFileSystem()
POSIX = pytest.mark.skipif(sys.platform == "win32", reason="needs symbolic links")


def test_a_second_snapshot_with_the_same_label_keeps_the_first(tmp_path: Path) -> None:
    root = tmp_path / "project"
    FS.write_text(str(root / "a" / "SKILL.md"), "state one")
    store = TarSnapshotStore(str(tmp_path / "snaps"))
    first = store.create("000007", str(root), ["a"])
    FS.write_text(str(root / "a" / "SKILL.md"), "state two")
    second = store.create("000007", str(root), ["a"])
    assert first != second
    FS.write_text(str(root / "a" / "SKILL.md"), "state three")
    store.restore(first, str(root))
    assert FS.read_text(str(root / "a" / "SKILL.md")) == "state one"
    store.restore(second, str(root))
    assert FS.read_text(str(root / "a" / "SKILL.md")) == "state two"


@POSIX
def test_a_link_in_a_skill_does_not_break_the_snapshot_or_its_restore(tmp_path: Path) -> None:
    root = tmp_path / "project"
    FS.write_text(str(root / "a" / "SKILL.md"), "before")
    (root / "a" / "link.md").symlink_to(root / "a" / "SKILL.md")
    store = TarSnapshotStore(str(tmp_path / "snaps"))
    snap = store.create("000001", str(root), ["a"])
    FS.write_text(str(root / "a" / "SKILL.md"), "after")
    store.restore(snap, str(root))
    assert FS.read_text(str(root / "a" / "SKILL.md")) == "before"


@POSIX
def test_walking_a_folder_skips_symbolic_links(tmp_path: Path) -> None:
    FS.write_text(str(tmp_path / "skill" / "SKILL.md"), "x")
    FS.write_text(str(tmp_path / "secret.txt"), "private")
    (tmp_path / "skill" / "leak.md").symlink_to(tmp_path / "secret.txt")
    assert FS.walk_files(str(tmp_path / "skill")) == ["SKILL.md"]
