# SPDX-License-Identifier: MIT
from navyk.app import queueing
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.scenes import long_session
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, make_world

PATH = "/t/s1.jsonl"


def _payload(session: str = "s1", path: str = PATH) -> dict[str, str]:
    return {"session_id": session, "transcript_path": path, "cwd": PROJECT}


def _code(result: object) -> ErrorCode:
    assert isinstance(result, Err)
    return result.failure.code


def test_a_long_session_is_queued_with_title_start_and_project() -> None:
    w = make_world()
    w.fs.write_text(PATH, long_session().text())
    queued = queueing.enqueue(w.deps, _payload())
    assert isinstance(queued, Ok)
    row = queued.value
    assert (row.session_id, row.title, row.started_at, row.tool_calls) == (
        "s1",
        "Ship it",
        "2026-12-01T09:00:00Z",
        13,
    )
    assert row.project == PROJECT
    assert w.queue.rows() == [row]


def test_skips_have_codes() -> None:
    w = make_world()
    assert (
        _code(queueing.enqueue(w.deps, {"session_id": "s1", "transcript_path": "/none"}))
        is ErrorCode.QUEUE_NO_TRANSCRIPT
    )
    w.fs.write_text(PATH, Transcript().many_calls(3).text())
    assert _code(queueing.enqueue(w.deps, _payload())) is ErrorCode.QUEUE_SHORT
    w.fs.write_text(PATH, long_session().user("navyk:review-session").text())
    assert _code(queueing.enqueue(w.deps, _payload())) is ErrorCode.QUEUE_REVIEW_SESSION


def test_a_background_pass_never_queues() -> None:
    w = make_world()
    w.fs.write_text(PATH, long_session().text())
    w.env.variables["NAVYK_CHILD"] = "1"
    assert _code(queueing.enqueue(w.deps, _payload())) is ErrorCode.QUEUE_REVIEW_SESSION


def test_a_reviewed_session_is_queued_again_only_when_it_grew() -> None:
    w = make_world()
    w.fs.write_text(PATH, long_session().text())
    w.queue.done = [{"session_id": "s1", "tool_calls": 13}]
    assert _code(queueing.enqueue(w.deps, _payload())) is ErrorCode.QUEUE_SEEN
    w.fs.write_text(PATH, long_session(calls=20).text())
    queued = queueing.enqueue(w.deps, _payload())
    assert isinstance(queued, Ok)
    assert queued.value.reviewed_tool_calls == 13


def test_requeue_replaces_the_entry_and_a_full_queue_takes_no_more() -> None:
    w = make_world("[review]\nqueue_max = 1\n")
    w.fs.write_text(PATH, long_session().text())
    assert isinstance(queueing.enqueue(w.deps, _payload()), Ok)
    assert isinstance(queueing.enqueue(w.deps, _payload()), Ok)
    assert len(w.queue.rows()) == 1
    w.fs.write_text("/t/s2.jsonl", long_session().text())
    assert _code(queueing.enqueue(w.deps, _payload("s2", "/t/s2.jsonl"))) is ErrorCode.QUEUE_FULL


def test_untrusted_sources_are_recorded() -> None:
    w = make_world()
    w.fs.write_text(PATH, long_session().tool("WebFetch", {"url": "https://x.example"}).text())
    queued = queueing.enqueue(w.deps, _payload())
    assert isinstance(queued, Ok)
    assert queued.value.untrusted_sources == ("WebFetch",)


def test_next_find_done_and_attempts() -> None:
    w = make_world()
    for sid, ended in (("a", "2"), ("b", "1")):
        w.fs.write_text(f"/t/{sid}.jsonl", long_session().text())
        queueing.enqueue(w.deps, _payload(sid, f"/t/{sid}.jsonl"))
        w.queue.queued = [
            r if r.session_id != sid else r.__class__(**{**r.__dict__, "ended_at": ended})
            for r in w.queue.queued
        ]
    first = queueing.next_pending(w.deps)
    assert first is not None
    assert first.session_id == "b"
    queueing.count_attempt(w.deps, "b")
    queueing.count_attempt(w.deps, "b")
    second = queueing.next_pending(w.deps)
    assert second is not None
    assert second.session_id == "a"
    assert queueing.find(w.deps, "zzz") is None
    assert queueing.pending_for(w.deps, PROJECT) == 2
    row = queueing.find(w.deps, "a")
    assert row is not None
    queueing.mark_done(w.deps, row, "applied")
    assert queueing.find(w.deps, "a") is None
    assert w.queue.done[0]["note"] == "applied"
    queueing.mark_done(w.deps, row, "again")
    assert len(w.queue.done) == 1


def test_the_project_comes_from_the_environment_first() -> None:
    w = make_world()
    assert queueing.project_of(w.deps, {"cwd": "/x"}) == "/x"
    assert queueing.project_of(w.deps, {}) == "/work/project"
    w.env.variables["CLAUDE_PROJECT_DIR"] = "/env/project"
    assert queueing.project_of(w.deps, {"cwd": "/x"}) == "/env/project"


def test_a_huge_transcript_is_read_only_up_to_the_cap() -> None:
    w = make_world("[review]\ntool_call_cap = 12\n")
    w.fs.write_text(PATH, long_session(calls=400).text())
    queued = queueing.enqueue(w.deps, _payload())
    assert isinstance(queued, Ok)
    assert queued.value.tool_calls == 12


def test_an_unreadable_transcript_is_a_result_not_an_exception() -> None:
    w = make_world()
    w.fs.write_text(PATH, long_session().text())
    w.fs.broken.add("s1.jsonl")
    assert _code(queueing.enqueue(w.deps, _payload())) is ErrorCode.IO_READ


def test_a_read_through_the_project_symlink_is_inside_whatever_the_spelling() -> None:
    w = make_world()
    w.fs.links["/mnt/proj"] = PROJECT
    t = long_session().tool("Read", {"file_path": "/mnt/proj/a.py"})
    w.fs.write_text(PATH, t.text())
    payload = {**_payload(), "cwd": "/mnt/proj"}
    queued = queueing.enqueue(w.deps, payload)
    assert isinstance(queued, Ok)
    assert queued.value.untrusted_sources == ()
