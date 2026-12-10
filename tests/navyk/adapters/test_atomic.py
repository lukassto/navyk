# SPDX-License-Identifier: MIT
"""Atomic writes and exclusive creation on the real file system, in a temporary folder."""

import errno
import os
import stat
import sys
import threading
from pathlib import Path

import pytest

from navyk.adapters.fs import LocalFileSystem
from navyk.ports.errors import PortError

FS = LocalFileSystem()
POSIX = sys.platform != "win32"


def _names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


def test_a_write_leaves_only_the_file_and_keeps_line_endings(tmp_path: Path) -> None:
    target = tmp_path / "skill" / "SKILL.md"
    FS.write_text(str(target), "a\nb\r\nc\n", 0o644)
    assert target.read_bytes() == b"a\nb\r\nc\n"
    assert _names(target.parent) == ["SKILL.md"]
    FS.write_text(str(target), "new\n", 0o644)
    assert target.read_text(encoding="utf-8") == "new\n"
    assert _names(target.parent) == ["SKILL.md"]


@pytest.mark.skipif(not POSIX, reason="file modes are POSIX")
def test_the_mode_of_an_existing_file_is_kept(tmp_path: Path) -> None:
    target = tmp_path / "f.txt"
    target.write_text("old", encoding="utf-8")
    target.chmod(0o640)
    FS.write_text(str(target), "new", 0o644)
    assert stat.S_IMODE(target.stat().st_mode) == 0o640
    fresh = tmp_path / "g.txt"
    FS.write_text(str(fresh), "x", 0o644)
    assert stat.S_IMODE(fresh.stat().st_mode) & 0o600 == 0o600


def test_a_failed_replace_keeps_the_old_file_and_removes_the_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "f.txt"
    target.write_text("old", encoding="utf-8")

    def broken(_self: Path, _target: object) -> None:
        raise OSError(errno.EIO, "injected")

    monkeypatch.setattr(Path, "replace", broken)
    with pytest.raises(PortError):
        FS.write_text(str(target), "new", 0o644)
    assert target.read_text(encoding="utf-8") == "old"
    assert _names(tmp_path) == ["f.txt"]


def test_a_failed_sync_removes_the_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_descriptor: int) -> None:
        raise OSError(errno.ENOSPC, "injected")

    monkeypatch.setattr(os, "fsync", broken)
    with pytest.raises(PortError):
        FS.write_text(str(tmp_path / "f.txt"), "new", 0o644)
    assert _names(tmp_path) == []


def test_a_stale_temporary_file_is_never_reused(tmp_path: Path) -> None:
    (tmp_path / "f.txt.navyk-tmp").write_text("junk", encoding="utf-8")
    FS.write_text(str(tmp_path / "f.txt"), "new", 0o644)
    assert (tmp_path / "f.txt").read_text(encoding="utf-8") == "new"
    assert (tmp_path / "f.txt.navyk-tmp").read_text(encoding="utf-8") == "junk"


def test_parallel_writers_never_leave_a_torn_file(tmp_path: Path) -> None:
    target = str(tmp_path / "f.txt")
    texts = [f"{n}\n" * 2000 for n in range(8)]
    start = threading.Barrier(len(texts))

    def work(text: str) -> None:
        start.wait()
        FS.write_text(target, text, 0o644)

    threads = [threading.Thread(target=work, args=(t,)) for t in texts]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert Path(target).read_text(encoding="utf-8") in texts
    assert _names(tmp_path) == ["f.txt"]


def test_exclusive_creation_has_one_winner(tmp_path: Path) -> None:
    target = str(tmp_path / "review.lock")
    winners: list[int] = []
    start = threading.Barrier(8)

    def work(number: int) -> None:
        start.wait()
        if FS.create_exclusive(target, f"{number}\n", 0o644):
            winners.append(number)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(winners) == 1
    assert Path(target).read_text(encoding="utf-8") == f"{winners[0]}\n"


def test_exclusive_creation_errors_become_port_errors(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(PortError):
        FS.create_exclusive(str(blocker / "child"), "x", 0o644)


def test_a_move_across_devices_copies_and_removes_the_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "s.txt"
    source.write_text("x", encoding="utf-8")

    def cross_device(_self: Path, _target: object) -> None:
        raise OSError(errno.EXDEV, "cross-device")

    monkeypatch.setattr(Path, "rename", cross_device)
    FS.move(str(source), str(tmp_path / "t" / "s.txt"), 0o755)
    assert (tmp_path / "t" / "s.txt").read_text(encoding="utf-8") == "x"
    assert not source.exists()
    monkeypatch.setattr(
        Path, "rename", lambda *_: (_ for _ in ()).throw(OSError(errno.EACCES, "x"))
    )
    with pytest.raises(PortError):
        FS.move(str(tmp_path / "t" / "s.txt"), str(tmp_path / "u.txt"), 0o755)


@pytest.mark.skipif(not POSIX, reason="symbolic links need POSIX")
def test_a_write_replaces_a_link_and_never_writes_through_it(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("keep", encoding="utf-8")
    link = tmp_path / "SKILL.md"
    link.symlink_to(outside)
    FS.write_text(str(link), "new", 0o644)
    assert outside.read_text(encoding="utf-8") == "keep"
    assert not link.is_symlink()
    assert link.read_text(encoding="utf-8") == "new"
