# SPDX-License-Identifier: MIT
"""Two real processes on one ledger and one lock file, in a temporary folder, without sleeps."""

import json
import subprocess
import sys
from pathlib import Path

from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.ledger import JsonlLedger
from tests.fakes.world import PLUGIN

ROWS = 60
WORKER = """
import sys
sys.path.insert(0, sys.argv[1])
from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.ledger import JsonlLedger
ledger = JsonlLedger(LocalFileSystem(), sys.argv[2])
for n in range(int(sys.argv[3])):
    ledger.append({"worker": sys.argv[4], "n": n})
"""


def _spawn(ledger: Path, name: str) -> subprocess.Popen[bytes]:
    command = [sys.executable, "-I", "-c", WORKER, str(PLUGIN), str(ledger), str(ROWS), name]
    return subprocess.Popen(command)  # noqa: S603 - our own interpreter and a fixed script


def test_two_processes_appending_never_share_an_id(tmp_path: Path) -> None:
    ledger = tmp_path / "state" / "ledger.jsonl"
    workers = [_spawn(ledger, name) for name in ("a", "b")]
    assert [w.wait() for w in workers] == [0, 0]
    rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
    assert sorted(r["id"] for r in rows) == list(range(1, 2 * ROWS + 1))
    for name in ("a", "b"):
        assert sorted(r["n"] for r in rows if r["worker"] == name) == list(range(ROWS))


def test_the_next_id_follows_the_rows_of_other_processes(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    ledger = JsonlLedger(LocalFileSystem(), str(path))
    assert ledger.append({"x": 1}) == 1
    assert _spawn(path, "c").wait() == 0
    assert ledger.append({"x": 2}) == ROWS + 2
