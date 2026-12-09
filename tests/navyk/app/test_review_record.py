# SPDX-License-Identifier: MIT
"""The reviewed record says exactly how many tool calls a review covered, and in how many tries."""

import argparse
import io
import json

from navyk.app import catchup, checkpoint, queueing
from navyk.app.explain import explain_session
from navyk.app.review import run_review
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from navyk.entry import explain_cli, log_cli, problems_cli
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

FOLDER = "/state/projects/-work-project"
PATH = f"{FOLDER}/now.jsonl"
PAYLOAD = {"session_id": "now", "transcript_path": PATH, "cwd": PROJECT}


def _put(w: World, calls: int) -> None:
    w.fs.write_text(PATH, Transcript().user("always use uv for python").many_calls(calls).text())


def _done(w: World) -> dict[str, object]:
    [row] = [r for r in w.queue.reviewed() if r["session_id"] == "now"]
    return row


def _review(w: World) -> None:
    assert isinstance(queueing.enqueue(w.deps, PAYLOAD), Ok)
    assert isinstance(run_review(w.deps, "now"), Ok)


def _skipped(w: World) -> Err:
    again = queueing.enqueue(w.deps, PAYLOAD)
    assert isinstance(again, Err)
    return again


def test_a_short_session_records_what_it_covered_and_one_attempt() -> None:
    w = make_world()
    _put(w, 14)
    _review(w)
    done = _done(w)
    assert (done["tool_calls"], done["reviewed_tool_calls"], done["attempts"]) == (14, 14, 1)


def test_a_session_reviewed_once_is_not_queued_again() -> None:
    w = make_world()
    _put(w, 14)
    _review(w)
    assert _skipped(w).failure.code is ErrorCode.QUEUE_SEEN
    assert isinstance(checkpoint.checkpoint(w.deps, PAYLOAD, "PreCompact"), Err)
    assert catchup.run(w.deps, PROJECT, "other") == 0
    assert queueing.find(w.deps, "now") is None
    assert len(w.reviewer.requests) == 1


def test_a_session_that_grows_reviews_only_the_new_part() -> None:
    w = make_world()
    _put(w, 14)
    _review(w)
    _put(w, 30)
    queued = queueing.enqueue(w.deps, PAYLOAD)
    assert isinstance(queued, Ok)
    assert (queued.value.reviewed_tool_calls, queued.value.tool_calls) == (14, 30)
    assert isinstance(run_review(w.deps, "now"), Ok)
    done = _done(w)
    assert (done["tool_calls"], done["reviewed_tool_calls"]) == (30, 30)
    assert queueing.find(w.deps, "now") is None


def test_a_session_longer_than_a_pass_covers_the_rest_in_a_second_pass() -> None:
    w = make_world()
    _put(w, 160)
    _review(w)
    first = _done(w)
    assert (first["tool_calls"], first["reviewed_tool_calls"]) == (150, 150)
    rest = queueing.find(w.deps, "now")
    assert rest is not None
    assert (rest.reviewed_tool_calls, rest.tool_calls) == (150, 160)
    assert isinstance(run_review(w.deps, "now"), Ok)
    last = _done(w)
    assert (last["tool_calls"], last["reviewed_tool_calls"], last["attempts"]) == (160, 160, 1)
    assert queueing.find(w.deps, "now") is None
    assert len(w.reviewer.requests) == 2


def test_the_pass_list_names_the_calls_of_each_pass() -> None:
    w = make_world()
    _put(w, 160)
    _review(w)
    run_review(w.deps, "now")
    out = io.StringIO()
    args = argparse.Namespace(session="now", limit=0, json=False)
    assert isinstance(problems_cli.run_problems(w.deps, args, out), Ok)
    text = out.getvalue()
    assert "pass 1 at" in text
    assert "tool calls 0 to 150" in text
    assert "pass 2 at" in text
    assert "tool calls 150 to 160" in text


def test_an_old_row_with_a_rounded_offset_still_reads_and_is_not_reviewed_again() -> None:
    w = make_world()
    _put(w, 160)
    w.queue.done = [
        {
            "session_id": "now",
            "project": PROJECT,
            "transcript_path": PATH,
            "tool_calls": 160,
            "reviewed_tool_calls": 150,
            "attempts": 0,
            "reviewed_at": "2026-12-01T10:00:00+00:00",
            "note": "no proposals",
        }
    ]
    assert _skipped(w).failure.code is ErrorCode.QUEUE_SEEN
    assert isinstance(checkpoint.checkpoint(w.deps, PAYLOAD, "PreCompact"), Err)


def test_explain_and_log_show_the_exact_numbers() -> None:
    w = make_world()
    _put(w, 14)
    _review(w)
    _put(w, 30)
    found = explain_session(w.deps, "now")
    assert isinstance(found, Ok)
    text = "\n".join(explain_cli.render(w.deps.catalog, found.value))
    assert "this pass reads tool calls 15 to 30 of 30" in text
    assert "up to tool call 14" in text
    w.fs.write_text(w.deps.paths.reviewed, json.dumps(_done(w)) + "\n")
    out = io.StringIO()
    args = argparse.Namespace(since="", session="", kind="", limit=0, json=False)
    assert isinstance(log_cli.run(w.deps, args, out), Ok)
    assert "reviewed: 14 tool calls, 1 attempt(s)" in out.getvalue()
