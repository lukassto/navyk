# SPDX-License-Identifier: MIT
"""A session that grows while a pass reads it keeps its unread tail in the queue."""

from dataclasses import replace

from navyk.app import queueing
from navyk.core.models import QueueRow
from tests.fakes.world import make_world


def test_a_session_that_ended_during_its_pass_keeps_its_unread_tail_in_the_queue() -> None:
    # A mid-session pass read 10 tool calls. The session then ended with 12 and was queued again
    # while that pass still ran. Finishing the pass must not drop the new row.
    w = make_world()
    first = QueueRow("s1", "/work/project", "/t.jsonl", 10, "2026-12-01T10:00:00+00:00")
    w.queue.save([replace(first, tool_calls=12)])
    queueing.mark_done(w.deps, first, "applied", covered=10, total=10)
    left = w.queue.rows()
    assert [(r.session_id, r.tool_calls, r.reviewed_tool_calls, r.attempts) for r in left] == [
        ("s1", 12, 10, 0)
    ]
    assert w.queue.done[0]["tool_calls"] == 10


def test_a_fully_read_session_leaves_the_queue() -> None:
    w = make_world()
    row = QueueRow("s1", "/work/project", "/t.jsonl", 12, "2026-12-01T10:00:00+00:00")
    w.queue.save([row])
    queueing.mark_done(w.deps, row, "applied", covered=12, total=12)
    assert w.queue.rows() == []
