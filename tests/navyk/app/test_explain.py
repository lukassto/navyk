# SPDX-License-Identifier: MIT
"""`navyk explain`: numbers about a session from the review's own steps, and nothing written."""

import argparse
import io
import json

from navyk.app import problems
from navyk.app.explain import explain_session
from navyk.core import explain as core
from navyk.core.codes import ErrorCode
from navyk.core.explain import Report
from navyk.core.result import Err, Ok
from navyk.entry import explain_cli
from tests.fakes.scenes import long_session, queue_session
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

FOLDER = "/state/projects/-work-project"
SUMMARY = "This session is being continued from a previous conversation "


def put(w: World, t: Transcript | str, session: str = "s1") -> str:
    path = f"{FOLDER}/{session}.jsonl"
    w.fs.write_text(path, t if isinstance(t, str) else t.text())
    return path


def report(w: World, target: str = "s1") -> Report:
    found = explain_session(w.deps, target)
    assert isinstance(found, Ok), found
    return found.value


def talk(turns: int) -> Transcript:
    t = Transcript()
    for n in range(turns):
        t.user(f"please change step {n} of the deploy script to use uv").bash(f"echo {n}")
    return t


def lines(w: World, r: Report) -> str:
    return "\n".join(explain_cli.render(w.deps.catalog, r))


def test_sixty_owner_turns_all_survive_and_the_verdict_is_enough() -> None:
    w = make_world()
    put(w, talk(60))
    r = report(w)
    assert (r.window.owner_turns, r.window.quotable) == (60, 60)
    assert (r.digest.owner_window, r.digest.owner_kept, r.digest.owner_dropped) == (60, 60, 0)
    assert r.digest.chars < r.digest.max_chars
    assert r.verdict == core.ENOUGH
    assert r.next_step == core.CATCH_UP


def test_compaction_summaries_and_injected_entries_are_not_owner_turns() -> None:
    w = make_world()
    t = talk(12).meta_user("skill body that was injected")
    t.user(SUMMARY + "x" * 5000)
    t.user("another summary")
    t.rows[-1]["isCompactSummary"] = True
    put(w, t)
    r = report(w)
    assert (r.window.owner_turns, r.window.summaries, r.window.meta) == (12, 2, 1)
    assert r.digest.summaries_skipped == 2
    assert r.verdict == core.ENOUGH


def test_a_session_of_summaries_only_has_no_owner_turns() -> None:
    w = make_world()
    t = Transcript().user("summary text of earlier work")
    t.rows[-1]["isCompactSummary"] = True
    put(w, t.many_calls(12))
    r = report(w)
    assert r.window.owner_turns == 0
    assert r.verdict == core.NO_OWNER_TURNS


def test_a_tainted_session_names_its_sources_and_is_applied_by_default() -> None:
    w = make_world()
    put(w, long_session().tool("WebSearch", {"query": "q"}).bash("curl -s x"))
    r = report(w)
    assert r.taint == ("Bash:fetch", "WebSearch")
    assert r.verdict == core.TAINTED
    text = lines(w, r)
    assert "taint: 2 outside source(s): Bash:fetch, WebSearch" in text
    assert "navyk rollback" in text
    assert "is staged" not in text


def test_a_tainted_session_is_staged_when_approval_is_tainted() -> None:
    w = make_world("[policy]\napproval = 'tainted'\n")
    put(w, long_session().tool("WebSearch", {"query": "q"}))
    assert "is staged for `navyk approve`" in lines(w, report(w))


def test_local_reads_are_counted_apart_and_do_not_taint() -> None:
    w = make_world()
    put(w, long_session().tool("Read", {"file_path": "/work/sibling/notes.md"}))
    r = report(w)
    assert (r.taint, r.local, r.verdict) == ((), ("local:Read",), core.ENOUGH)
    assert "local reads: 1 source(s): local:Read" in lines(w, r)


def test_a_short_session_waits() -> None:
    w = make_world()
    put(w, Transcript().user("fix the build please").bash("ls"))
    r = report(w)
    assert r.verdict == core.SHORT
    assert r.next_step == core.WAIT_SHORT


def test_owner_turns_too_short_to_quote_are_named() -> None:
    w = make_world()
    put(w, Transcript().user("ok").many_calls(12))
    r = report(w)
    assert (r.window.owner_turns, r.window.quotable) == (1, 0)
    assert r.verdict == core.NOT_QUOTABLE
    assert "no owner turn available" in lines(w, r)


def test_a_lost_owner_turn_is_reported_as_dropped() -> None:
    lost = core.verdict(
        core.Window(tool_calls=20, owner_turns=5, quotable=5),
        core.DigestNumbers(owner_window=5, owner_kept=0),
        min_tool_calls=10,
        tainted=False,
    )
    assert lost == core.OWNER_LOST
    assert core.DigestNumbers(owner_window=5, owner_kept=2).owner_dropped == 3


def test_a_queued_session_shows_attempts_and_the_retry_step() -> None:
    w = make_world()
    queue_session(w, attempts=2)
    r = report(w)
    assert r.queue.queued
    assert r.next_step == core.RETRY
    assert "navyk retry s1" in lines(w, r)


def test_a_deferred_session_waits_with_its_reason() -> None:
    w = make_world()
    queue_session(w, deferred=1, defer_reason="limit", retry_after="2026-12-01T12:00:00")
    r = report(w)
    assert r.next_step == core.WAIT_DEFERRED
    assert r.next_params["reason"] == "limit"


def test_a_session_reviewed_without_proposals_points_to_requeue() -> None:
    w = make_world()
    queue_session(w)
    w.queue.save([])
    done = {"session_id": "s1", "tool_calls": 13, "reviewed_at": "2026-12-03T10:00:00"}
    w.queue.save_reviewed([{**done, "note": "no proposals"}])
    r = report(w)
    assert r.queue.reviewed
    assert (r.next_step, r.next_params) == (core.REQUEUE, {"date": "2026-12-03"})


def test_a_session_reviewed_with_drafts_needs_nothing() -> None:
    w = make_world()
    queue_session(w)
    w.queue.save([])
    w.queue.save_reviewed([{"session_id": "s1", "tool_calls": 13, "note": "applied"}])
    assert report(w).next_step == core.DONE


def test_review_off_is_the_next_step_of_an_unreviewed_session() -> None:
    w = make_world("[review]\nenabled = false\n")
    put(w, long_session())
    r = report(w)
    assert (r.review_enabled, r.next_step) == (False, core.ENABLE)


def test_an_unknown_id_and_a_path_outside_the_projects_folder_are_refused() -> None:
    w = make_world()
    missing = explain_session(w.deps, "nope")
    assert isinstance(missing, Err)
    assert missing.failure.code is ErrorCode.EXPLAIN_NOT_FOUND
    w.fs.write_text("/elsewhere/x.jsonl", long_session().text())
    outside = explain_session(w.deps, "/elsewhere/x.jsonl")
    assert isinstance(outside, Err)
    assert outside.failure.code is ErrorCode.EXPLAIN_OUTSIDE
    gone = explain_session(w.deps, f"{FOLDER}/none.jsonl")
    assert isinstance(gone, Err)
    assert gone.failure.code is ErrorCode.EXPLAIN_NOT_FOUND


def test_a_relocated_navyk_home_still_finds_transcripts_in_the_default_projects_folder() -> None:
    w = make_world()
    default = "/home/owner/.claude/projects/-work-project"
    assert not default.startswith("/state/projects")
    w.fs.write_text(f"{default}/s9.jsonl", long_session().text())
    # By id: never queued, so only the default folder knows it.
    assert report(w, "s9").session == "s9"
    # By path: no longer refused as outside.
    assert report(w, f"{default}/s9.jsonl").session == "s9"


def test_a_reviewed_session_is_found_by_its_recorded_transcript_path() -> None:
    w = make_world()
    path = "/elsewhere/projects/p/s8.jsonl"
    w.fs.write_text(path, long_session().text())
    w.queue.save_reviewed([{"session_id": "s8", "transcript_path": path}])
    assert report(w, "s8").session == "s8"


def test_a_path_resolves_like_an_id() -> None:
    w = make_world()
    path = put(w, long_session())
    assert report(w, path) == report(w, "s1")


def test_a_damaged_line_is_counted_and_the_rest_still_reads() -> None:
    w = make_world()
    broken = '{"type": "user", "message": {"content": "cut off'
    put(w, long_session().text() + broken + "\n")
    r = report(w)
    assert r.window.damaged == 1
    assert r.window.tool_calls == 13


def test_a_readable_subagent_is_counted() -> None:
    w = make_world()
    put(w, long_session().agent_call("a1"))
    sub = Transcript().assistant("ok").sidechain().text()
    w.fs.write_text(f"{FOLDER}/s1/subagents/agent-a1.jsonl", sub)
    r = report(w)
    assert (r.subagents_found, r.subagents_lost) == (1, 0)
    assert r.taint == ()


def test_an_unreadable_subagent_taints_and_writes_no_problem_row() -> None:
    w = make_world()
    put(w, long_session().agent_call("gone"))
    r = report(w)
    assert (r.subagents_found, r.subagents_lost) == (0, 1)
    assert r.taint == ("subagent:unreadable",)
    assert problems.rows(w.deps) == []


def test_explain_writes_nothing() -> None:
    w = make_world()
    queue_session(w)

    def state() -> tuple[object, ...]:
        return (dict(w.fs.files), w.queue.rows(), w.queue.reviewed(), w.ledger.entries())

    before = state()
    report(w)
    assert state() == before


def test_json_has_numbers_and_no_text() -> None:
    w = make_world()
    put(w, talk(20).bash("secret-marker-command"))
    out = io.StringIO()
    done = explain_cli.run(w.deps, argparse.Namespace(session="s1", json=True), out)
    assert isinstance(done, Ok)
    body = json.loads(out.getvalue())
    assert body["window"]["owner_turns"] == 20
    assert body["digest"]["owner_dropped"] == 0
    assert "secret-marker-command" not in out.getvalue()
    assert "deploy script" not in out.getvalue()
    assert PROJECT not in out.getvalue()
