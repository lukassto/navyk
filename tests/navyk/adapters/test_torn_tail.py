# SPDX-License-Identifier: MIT
"""A line cut off by a crash must never swallow the row appended after it."""

from pathlib import Path

from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.jsonl import append_row, read_rows
from navyk.adapters.ledger import JsonlLedger
from navyk.adapters.queue import JsonlQueue
from navyk.app import health, problems
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.world import make_world

TORN = '{"id": 9999, "act'


def test_an_appended_row_stays_on_its_own_line() -> None:
    fs = MemoryFileSystem()
    fs.write_text("/x.jsonl", '{"a": 1}\n' + TORN)
    append_row(fs, "/x.jsonl", {"b": 2})
    assert read_rows(fs, "/x.jsonl") == [{"a": 1}, {"b": 2}]
    append_row(fs, "/x.jsonl", {"c": 3})
    assert fs.files["/x.jsonl"].count("\n") == 4  # no extra blank line after a clean end


def test_the_ledger_keeps_the_new_row_and_never_reuses_the_torn_id(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    ledger = JsonlLedger(LocalFileSystem(), str(path))
    assert ledger.append({"action": "create"}) == 1
    with path.open("a", encoding="utf-8") as handle:
        handle.write(TORN)
    new_id = ledger.append({"action": "patch"})
    assert new_id == 10000
    assert [e["id"] for e in ledger.entries()] == [1, new_id]
    assert ledger.append({"action": "patch"}) == 10001


def test_a_torn_ledger_line_is_counted_as_damaged_once() -> None:
    w = make_world()
    w.fs.write_text(w.deps.paths.ledger, TORN)
    append_row(w.fs, w.deps.paths.ledger, {"id": 10000, "action": "create"})
    assert health.damaged(w.deps) == {"ledger.jsonl": 1}


def test_a_torn_problem_row_does_not_swallow_the_next_one() -> None:
    w = make_world()
    name = w.deps.settings.string("files.problems")
    w.deps.logs.append(name, '{"at": "2026-12-08T10:00:00+00:00", "kind": "rev')
    problems.record(w.deps, "review", ErrorCode.REVIEW_BUSY)
    assert [p.code for p in problems.rows(w.deps)] == ["E_REVIEW_BUSY"]


def test_the_queue_is_rewritten_whole_so_a_torn_tail_cannot_stick() -> None:
    fs = MemoryFileSystem()
    store = JsonlQueue(fs, "/q.jsonl", "/r.jsonl")
    fs.write_text("/q.jsonl", TORN)
    row = QueueRow("s1", "/p", "/t", 5, "2026-12-08T10:00:00+00:00")
    store.save([row])
    assert store.rows() == [row]
    fs.write_text("/r.jsonl", TORN)
    store.save_reviewed([{"session_id": "s1"}])
    assert store.reviewed() == [{"session_id": "s1"}]
