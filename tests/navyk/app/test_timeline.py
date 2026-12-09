# SPDX-License-Identifier: MIT
"""`navyk log`: one timeline merged from the ledger, reviews, problems, staged items, queue."""

import argparse
import io
import json

import pytest

from navyk.app import doctor, timeline
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from navyk.core.timeline import Event
from navyk.entry import log_cli
from tests.fakes.scenes import queue_session
from tests.fakes.world import World, make_world

NINE = "2026-12-08T09:{minute}:00+00:00"


def _put(w: World, path: str, *rows: object) -> None:
    w.fs.files[path] = "".join(
        (r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n" for r in rows
    )


def _run(w: World, *, since: str = "", kind: str = "", limit: int = 0, json: bool = False) -> str:
    out = io.StringIO()
    args = argparse.Namespace(since=since, session="", kind=kind, limit=limit, json=json)
    assert isinstance(log_cli.run(w.deps, args, out), Ok)
    return out.getvalue()


def _events(
    w: World, since: str = "", session: str = "", kind: str = "", limit: int = 0
) -> list[Event]:
    done = timeline.gather(w.deps, timeline.Options(since, session, kind, limit))
    assert isinstance(done, Ok)
    return list(done.value.events)


def _world() -> World:
    w = make_world()
    p = w.deps.paths
    session = "abcdef123456"
    _put(
        w,
        p.ledger,
        {
            "at": NINE.format(minute="00"),
            "action": "create",
            "label": "git-fix",
            "session": session,
        },
        {"at": "2026-12-06T09:00:00+00:00", "action": "rollback", "rollback_of": 1, "label": "g"},
        {
            "at": NINE.format(minute="30"),
            "action": "reject",
            "label": "",
            "session": session,
            "code": "E_SCAN_SECRET",
        },
        {"at": NINE.format(minute="40"), "action": "eval", "label": "git-fix", "verdict": "helps"},
        {"at": NINE.format(minute="50"), "action": "requeue", "label": "zzzz9999"},
    )
    _put(
        w,
        p.reviewed,
        {
            "session_id": session,
            "reviewed_at": "2026-12-08T08:00:00+00:00",
            "tool_calls": 42,
            "note": "no_proposals",
            "untrusted_sources": ["WebFetch"],
            "digest_stats": {"anything": 1},
        },
    )
    _put(
        w,
        p.logs + "/problems.jsonl",
        {
            "at": NINE.format(minute="31"),
            "kind": "review",
            "stage": "scan",
            "code": "E_SCAN_SECRET",
            "message": "free text must never show",
            "session": session,
            "attempt": 1,
            "outcome": "given_up",
        },
    )
    return w


def test_events_are_merged_newest_last_with_short_ids_and_codes() -> None:
    text = _run(_world())
    lines = text.splitlines()
    assert [ln.split()[2] for ln in lines] == [
        "rollback",
        "review",
        "change",
        "change",
        "problem",
        "eval",
        "requeue",
    ]
    assert "2026-12-08 09:30  change    abcdef12  refused a proposal -  [E_SCAN_SECRET]" in lines
    assert "free text" not in text
    assert "digest" not in text
    assert "1 untrusted source(s)" in text


def test_filters_by_kind_session_since_and_limit() -> None:
    w = _world()
    assert [e.kind for e in _events(w, kind="problem")] == ["problem"]
    assert {e.session for e in _events(w, session="abcdef")} == {"abcdef123456"}
    assert "rollback" not in {e.kind for e in _events(w, since="today")}
    assert "rollback" not in {e.kind for e in _events(w, since="2026-12-07")}
    assert len(_events(w, since="7d")) == 7
    assert len(_events(w, limit=2)) == 2
    assert _events(w, limit=2)[-1].kind == "requeue"


def test_a_bad_since_is_a_result_with_a_code() -> None:
    done = timeline.gather(make_world().deps, timeline.Options(since="last week"))
    assert isinstance(done, Err)
    assert done.failure.code == ErrorCode.LOG_SINCE


def test_empty_state_names_the_start() -> None:
    w = make_world()
    assert _run(w, since="today") == "nothing recorded since today\n"
    assert _run(w) == "nothing recorded\n"


def test_damaged_rows_are_skipped_and_counted() -> None:
    w = make_world()
    _put(
        w,
        w.deps.paths.ledger,
        "{not json",
        '["a list"]',
        {"at": "yesterday", "action": "create"},
        {"at": NINE.format(minute="00"), "action": "create", "label": "ok"},
    )
    text = _run(w)
    assert "created skill ok" in text
    assert text.splitlines()[-1] == "3 damaged row(s) skipped"


def test_hidden_characters_and_free_text_are_neutralised() -> None:
    w = make_world()
    label = "evil\u202eskill\x1b[31m" + "x" * 200
    _put(
        w,
        w.deps.paths.ledger,
        {"at": NINE.format(minute="00"), "action": "create", "label": label, "session": "s\u200b1"},
        {"at": NINE.format(minute="01"), "action": "eval", "label": "n", "verdict": "a\nb"},
    )
    text = _run(w)
    assert "\u202e" not in text
    assert "\x1b" not in text
    assert "\u200b" not in text
    assert "evil?skill?[31m" in text
    assert "evaluated skill n: -" in text
    assert "x" * 100 not in text


def test_json_shape() -> None:
    document = json.loads(_run(_world(), json=True, kind="problem"))
    assert set(document) == {"since", "skipped", "cut", "events"}
    assert document["events"] == [
        {
            "at": "2026-12-08T09:31:00+00:00",
            "kind": "problem",
            "session": "abcdef123456",
            "message": "problem at stage scan, given_up, attempt 1",
            "code": "E_SCAN_SECRET",
        }
    ]


def test_only_the_tail_of_a_huge_file_is_read() -> None:
    w = make_world("[timeline]\nread_bytes = 400\n")
    rows = [
        {"at": NINE.format(minute=f"{i:02d}"), "action": "create", "label": f"skill{i:02d}"}
        for i in range(40)
    ]
    _put(w, w.deps.paths.ledger, *rows)
    text = _run(w, limit=100)
    assert "skill39" in text
    assert "skill00" not in text
    assert "only the newest 400 bytes" in text
    assert "damaged" not in text  # the cut first line is not a damaged row


def test_staged_items_and_the_queue_show_status_and_waiting_reason() -> None:
    w = make_world()
    base = {"kind": "create", "label": "docs", "provenance": {"session": "sess0001"}}
    for item, status, extra in (
        ("aaaaaaaa", "pending", {"staged_at": "2026-12-08T07:00:00+00:00"}),
        ("bbbbbbbb", "applied", {"closed_at": "2026-12-08T07:10:00+00:00"}),
        ("cccccccc", "rejected", {"closed_at": "2026-12-08T07:20:00+00:00"}),
    ):
        meta = {"id": item, "status": status, **base, **extra, "proposal": {"text": "SECRET BODY"}}
        w.fs.files[f"{w.deps.paths.staged}/{item}/item.json"] = json.dumps(meta, indent=1)
    _put(
        w,
        w.deps.paths.ledger,
        {"at": "2026-12-08T06:00:00+00:00", "action": "stage", "label": "d", "staged": "aaaaaaaa"},
        {
            "at": "2026-12-08T06:05:00+00:00",
            "action": "stage",
            "label": "gone",
            "staged": "dddddddd",
        },
    )
    queue_session(w, session="waits0001", defer_reason="limit")
    text = _run(w)
    assert "waits for approval: create docs (aaaaaaaa)" in text
    assert "approved: create docs (bbbbbbbb)" in text
    assert "rejected: create docs (cccccccc)" in text
    assert "staged gone as dddddddd" in text
    assert "staged d as aaaaaaaa" not in text  # the item on disk speaks for itself
    assert "held back by limit" in text
    assert "SECRET BODY" not in text


def test_the_log_never_writes() -> None:
    w = _world()
    before = dict(w.fs.files)
    _run(w)
    assert w.fs.files == before


def test_doctor_points_to_the_log_only_when_problems_exist() -> None:
    assert "navyk log" not in doctor.report(make_world().deps)
    w = _world()
    w.fs.files[w.deps.paths.logs + "/problems.jsonl"] = json.dumps(
        {
            "at": "2026-12-08T09:00:00+00:00",
            "kind": "review",
            "stage": "scan",
            "code": "E_SCAN_SECRET",
        }
    )
    assert "navyk log --since 7d" in doctor.report(w.deps)


def test_an_unreadable_file_counts_as_skipped() -> None:
    w = make_world()
    _put(w, w.deps.paths.ledger, {"at": NINE.format(minute="00"), "action": "create"})
    w.fs.broken.add(w.deps.paths.ledger)
    assert _run(w).splitlines()[-1] == "1 damaged row(s) skipped"


def test_a_limit_must_be_positive() -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        log_cli._positive("0")
    assert log_cli._positive("5") == 5
