# SPDX-License-Identifier: MIT
"""The bounded logs folder, on the fake file system and on a real temporary folder."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.logs import BoundedLogs
from navyk.core.logpolicy import LogLimits
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.small import FakeClock

LIMITS = LogLimits(max_bytes=200, keep=2, budget_bytes=1000, max_age_days=30, capture_bytes=50)
MARK = "[truncated {n} bytes]"


def _logs(
    fs: MemoryFileSystem | LocalFileSystem, folder: str, now: datetime | None = None
) -> BoundedLogs:
    clock = FakeClock()
    return BoundedLogs(fs, folder, LIMITS, ["hooks.log"], MARK, (lambda: now) if now else clock.now)


def test_appending_far_past_the_cap_keeps_a_live_file_and_a_few_rotated_ones() -> None:
    fs = MemoryFileSystem(FakeClock().now)
    logs = _logs(fs, "/l")
    for index in range(100):
        logs.append("hooks.log", f"line {index:03d} " + "x" * 30 + "\n")
    names = sorted(fs.list_dir("/l"))
    assert names == ["hooks.log", "hooks.log.1", "hooks.log.2"]
    assert all((fs.size(f"/l/{n}") or 0) <= LIMITS.max_bytes for n in names)
    assert "line 099" in logs.read("hooks.log")  # the newest rows survive
    assert "line 000" not in logs.read("hooks.log")


def test_one_huge_append_is_cut_with_a_marker() -> None:
    fs = MemoryFileSystem(FakeClock().now)
    logs = _logs(fs, "/l")
    logs.append("hooks.log", "y" * 1000)
    text = fs.files["/l/hooks.log"]
    assert text.endswith("[truncated 800 bytes]")
    assert len(text.encode()) < 230


def test_write_cuts_captured_output_to_the_capture_limit() -> None:
    fs = MemoryFileSystem(FakeClock().now)
    logs = _logs(fs, "/l")
    logs.write("s1.review.log", "z" * 500)
    assert fs.files["/l/s1.review.log"] == "z" * 50 + "[truncated 450 bytes]"


def test_prune_enforces_age_and_budget_but_never_the_live_log() -> None:
    fs = MemoryFileSystem(FakeClock().now)
    clock = FakeClock()
    logs = _logs(fs, "/l")
    fs.write_text("/l/hooks.log", "live\n")
    for index in range(8):
        path = f"/l/s{index}.log"
        fs.write_text(path, "q" * 200)
        fs.times[path] = clock.now() - timedelta(days=index + 1)
    fs.write_text("/l/ancient.log", "old")
    fs.times["/l/ancient.log"] = clock.now() - timedelta(days=90)
    removed = logs.prune()
    assert removed >= 4
    assert not fs.is_file("/l/ancient.log")
    assert fs.is_file("/l/hooks.log")
    assert logs.usage().bytes_used <= LIMITS.budget_bytes
    assert fs.is_file("/l/s0.log")  # the newest per-pass log stays


def test_a_per_pass_log_over_the_cap_is_clipped_to_its_tail() -> None:
    fs = MemoryFileSystem(FakeClock().now)
    logs = _logs(fs, "/l")
    fs.write_text("/l/s1.log", "a" * 300 + "END")
    logs.prune()
    text = fs.files["/l/s1.log"]
    assert text.endswith("END")
    assert text.startswith("[truncated")
    assert len(text.encode()) <= 230


def test_on_a_real_folder_the_logs_stay_under_the_budget(tmp_path: Path) -> None:
    folder = str(tmp_path / "logs")
    now = datetime.now(UTC)
    logs = _logs(LocalFileSystem(), folder, now)
    for index in range(2000):
        logs.append("hooks.log", f"{index} " + "w" * 60 + "\n")
        logs.append("problems.jsonl", '{"n": ' + str(index) + ', "pad": "' + "p" * 40 + '"}\n')
        if index % 50 == 0:
            logs.write(f"s{index}.review.log", "o" * 500)
            logs.prune()
    logs.prune()
    total = sum(p.stat().st_size for p in Path(folder).iterdir())
    assert total <= LIMITS.budget_bytes
    assert logs.usage().bytes_used == total
    assert "1999" in logs.read("hooks.log")
