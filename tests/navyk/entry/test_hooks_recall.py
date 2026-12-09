# SPDX-License-Identifier: MIT
"""The SessionEnd handler with fakes: indexing comes after queueing and never breaks the hook."""

from navyk.entry import hooks
from tests.fakes.recall_scenes import FOLDER, world_on
from tests.fakes.scenes import long_session
from tests.fakes.world import PROJECT, World, make_world

PATH = f"{FOLDER}/s1.jsonl"
PAYLOAD = {"session_id": "s1", "transcript_path": PATH, "cwd": PROJECT}


def _session(w: World) -> None:
    w.fs.write_text(PATH, long_session().text())


def test_the_finished_session_is_queued_reviewed_and_indexed() -> None:
    w = world_on()
    _session(w)
    hooks._session_end(w.deps, PAYLOAD)
    assert [r.session_id for r in w.queue.rows()] == ["s1"]
    assert len(w.runner.detached) == 1
    assert [p.text for p in w.recall.docs["s1"].passages] == [
        "always use uv for python in this project",
        "I will run the tests now",
    ]


def test_a_short_session_is_not_queued_but_is_still_indexed() -> None:
    w = world_on()
    w.fs.write_text(PATH, long_session(calls=0).text())
    hooks._session_end(w.deps, PAYLOAD)
    assert w.queue.rows() == []
    assert "s1" in w.recall.docs


def test_nothing_is_indexed_while_recall_is_off() -> None:
    w = make_world()
    _session(w)
    hooks._session_end(w.deps, PAYLOAD)
    assert w.recall.docs == {}


def test_a_failing_index_leaves_one_log_line_and_the_review_still_starts() -> None:
    w = world_on()
    _session(w)
    w.recall.fail = True
    hooks._session_end(w.deps, PAYLOAD)
    assert len(w.runner.detached) == 1
    log = w.fs.files["/state/navyk/logs/hooks.log"]
    assert log == "2026-12-08T10:00:00+00:00 E_RECALL_INDEX hook=recall_index\n"


def test_a_session_without_text_is_a_normal_skip_and_not_logged() -> None:
    w = world_on()
    w.fs.write_text(PATH, long_session().text().replace('"text"', '"image"'))
    hooks._session_end(w.deps, PAYLOAD)
    assert "/state/navyk/logs/hooks.log" not in w.fs.files
