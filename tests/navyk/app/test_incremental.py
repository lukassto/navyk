# SPDX-License-Identifier: MIT
"""A long session is reviewed in parts, and learning does not wait for SessionEnd."""

from navyk.app import checkpoint, queueing
from navyk.app.review import run_review
from navyk.core.result import Err, Ok
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, make_world

PATH = "/state/projects/-work-project/now.jsonl"
PAYLOAD = {"session_id": "now", "transcript_path": PATH, "cwd": PROJECT}


def test_a_session_that_grows_across_three_checkpoints_is_reviewed_in_parts() -> None:
    w = make_world("[review]\nmid_session_every = 10\n")
    t = Transcript().user("always use uv for python", "2026-12-01T09:00:00Z")
    seen: list[int] = []
    for _ in range(3):
        t.many_calls(12)
        w.fs.write_text(PATH, t.text())
        assert isinstance(checkpoint.checkpoint(w.deps, PAYLOAD, "Stop"), Ok)
        row = queueing.find(w.deps, "now")
        assert row is not None
        seen.append(row.reviewed_tool_calls)
        assert isinstance(run_review(w.deps, "now"), Ok)
    assert seen == [0, 12, 24]  # each pass continued where the last one stopped
    assert len(w.reviewer.requests) == 3
    assert w.queue.reviewed()[-1]["tool_calls"] == 36
    assert queueing.find(w.deps, "now") is None  # no SessionEnd was needed


def test_no_new_tool_calls_means_no_new_review() -> None:
    w = make_world("[review]\nmid_session_every = 10\n")
    w.fs.write_text(PATH, Transcript().many_calls(12).text())
    assert isinstance(checkpoint.checkpoint(w.deps, PAYLOAD, "Stop"), Ok)
    run_review(w.deps, "now")
    again = checkpoint.checkpoint(w.deps, PAYLOAD, "PreCompact")
    assert isinstance(again, Err)  # even at a compaction, nothing new happened
    assert queueing.find(w.deps, "now") is None


def test_a_very_long_session_is_picked_up_by_later_passes_not_cut() -> None:
    w = make_world("[review]\npass_tool_calls = 10\n")
    w.fs.write_text(PATH, Transcript().user("always use uv").many_calls(25).text())
    assert isinstance(queueing.enqueue(w.deps, PAYLOAD), Ok)
    passes = 0
    while queueing.find(w.deps, "now") is not None and passes < 10:
        assert isinstance(run_review(w.deps, "now"), Ok)
        passes += 1
    assert passes == 3
    assert w.queue.reviewed()[-1]["tool_calls"] == 25
