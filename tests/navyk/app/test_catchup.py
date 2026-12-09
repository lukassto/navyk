# SPDX-License-Identifier: MIT
"""Sessions that never fired SessionEnd are queued at a later start."""

from datetime import timedelta

from navyk.app import catchup, checkpoint, notice
from navyk.core.result import Ok
from tests.fakes.scenes import long_session, queue_session
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

FOLDER = "/state/projects/-work-project"


def _transcript(w: World, session: str, text: str | None = None, *, age_minutes: int = 120) -> None:
    path = f"{FOLDER}/{session}.jsonl"
    w.fs.write_text(path, text or long_session().text())
    w.fs.times[path] = w.clock.now() - timedelta(minutes=age_minutes)


def test_earlier_finished_sessions_are_queued_up_to_the_cap() -> None:
    w = make_world("[review]\ncatchup_max = 2\n")
    for name in ("a", "b", "c"):
        _transcript(w, name)
    assert catchup.run(w.deps, PROJECT, "current") == 2
    assert len(w.queue.rows()) == 2


def test_the_running_a_recent_a_short_and_a_known_session_are_left_alone() -> None:
    w = make_world()
    _transcript(w, "current")
    _transcript(w, "fresh", age_minutes=1)
    _transcript(w, "short", Transcript().many_calls(2).text())
    _transcript(w, "known")
    _transcript(w, "done")
    w.queue.done = [{"session_id": "done", "tool_calls": 13}]
    w.queue.queued = []
    queue_session(w, session="known")
    assert catchup.run(w.deps, PROJECT, "current") == 0
    assert [r.session_id for r in w.queue.rows()] == ["known"]


def test_a_short_session_is_not_read_again_at_the_next_start() -> None:
    w = make_world()
    _transcript(w, "short", Transcript().many_calls(2).text())
    assert catchup.run(w.deps, PROJECT, "current") == 0
    path = f"{FOLDER}/short.jsonl"
    w.fs.files[path] = long_session().text()  # same modified time: the stamp says it was seen
    assert catchup.run(w.deps, PROJECT, "current") == 0


def test_a_review_that_is_off_catches_up_nothing() -> None:
    w = make_world("[review]\nenabled = false\n")
    _transcript(w, "a")
    assert catchup.run(w.deps, PROJECT, "current") == 0


def test_session_start_queues_and_starts_a_review() -> None:
    w = make_world()
    _transcript(w, "a")
    notice.session_start(w.deps, {"source": "startup", "cwd": PROJECT, "session_id": "now"})
    assert [r.session_id for r in w.queue.rows()] == ["a"]
    assert w.runner.detached


def test_a_stop_checkpoint_also_catches_up() -> None:
    w = make_world("[review]\nmid_session_every = 10\n")
    _transcript(w, "a")
    _transcript(w, "now", age_minutes=0)
    payload = {
        "session_id": "now",
        "transcript_path": f"{FOLDER}/now.jsonl",
        "cwd": PROJECT,
        "hook_event_name": "Stop",
    }
    assert isinstance(checkpoint.checkpoint(w.deps, payload, "Stop"), Ok)
    assert {r.session_id for r in w.queue.rows()} == {"now", "a"}
