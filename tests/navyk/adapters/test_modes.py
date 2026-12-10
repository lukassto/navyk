# SPDX-License-Identifier: MIT
"""The real file system creates exactly the modes it is asked for, and no umask is bypassed."""

import contextlib
import os
import stat
from collections.abc import Iterator
from pathlib import Path

from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.snapshots import TarSnapshotStore

FS = LocalFileSystem()


@contextlib.contextmanager
def _umask(value: int = 0o022) -> Iterator[None]:
    old = os.umask(value)
    try:
        yield
    finally:
        os.umask(old)


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_new_files_and_the_folders_made_for_them_follow_the_requested_mode(tmp_path: Path) -> None:
    with _umask():
        FS.write_text(str(tmp_path / "a" / "b" / "state.json"), "x", 0o600)
        FS.append_text(str(tmp_path / "c" / "log.jsonl"), "x\n", 0o600)
        assert FS.create_exclusive(str(tmp_path / "d" / "lock"), "t", 0o600)
        for name in ("a/b/state.json", "c/log.jsonl", "d/lock"):
            assert _mode(tmp_path / name) == 0o600
        for name in ("a", "a/b", "c", "d"):  # every missing folder, not only the last one
            assert _mode(tmp_path / name) == 0o700


def test_project_files_honour_the_umask_and_are_never_world_writable(tmp_path: Path) -> None:
    with _umask():
        FS.write_text(str(tmp_path / "skills" / "x" / "SKILL.md"), "x", 0o644)
        assert _mode(tmp_path / "skills" / "x" / "SKILL.md") == 0o644
        assert _mode(tmp_path / "skills" / "x") == 0o755
        os.umask(0o077)
        FS.write_text(str(tmp_path / "other.md"), "x", 0o644)
        assert _mode(tmp_path / "other.md") == 0o600  # the umask only takes bits away


def test_a_replaced_file_keeps_its_mode_minus_write_for_others_but_a_private_one_is_tightened(
    tmp_path: Path,
) -> None:
    with _umask():
        shared, private = tmp_path / "s.sh", tmp_path / "p.json"
        for path in (shared, private):
            path.write_text("old", encoding="utf-8")
            path.chmod(0o777)
        FS.write_text(str(shared), "new", 0o644)
        FS.write_text(str(private), "new", 0o600)
        assert _mode(shared) == 0o755
        assert _mode(private) == 0o600


def test_snapshots_and_their_folder_are_private(tmp_path: Path) -> None:
    with _umask():
        (tmp_path / "root" / "a").mkdir(parents=True)
        (tmp_path / "root" / "a" / "SKILL.md").write_text("x", encoding="utf-8")
        store = TarSnapshotStore(str(tmp_path / "state" / "snapshots"))
        made = store.create("000001", str(tmp_path / "root"), ["a"])
        assert _mode(Path(made)) == 0o600
        assert _mode(tmp_path / "state" / "snapshots") == 0o700


def test_mode_of_and_set_mode_report_and_change_the_bits(tmp_path: Path) -> None:
    with _umask():
        (tmp_path / "f").write_text("x", encoding="utf-8")
        FS.set_mode(str(tmp_path / "f"), 0o640)
        assert FS.mode_of(str(tmp_path / "f")) == 0o640
        assert FS.mode_of(str(tmp_path / "missing")) is None
