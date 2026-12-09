# SPDX-License-Identifier: MIT
"""Every history file has a bound, and the stuck reviews are said at the start."""

import json
from datetime import timedelta

from navyk.app import housekeeping, notice, queueing
from tests.fakes.scenes import queue_session
from tests.fakes.world import PROJECT, make_world

START = {"source": "startup", "cwd": PROJECT}


def test_old_digests_of_unqueued_sessions_and_old_closed_proposals_go() -> None:
    w = make_world("[state]\nclosed_staged_keep = 1\ndigest_max_age_days = 14\n")
    queue_session(w, session="queued")
    for name in ("queued", "gone"):
        path = f"{w.deps.paths.digests}/{name}.md"
        w.fs.write_text(path, "digest")
        w.fs.times[path] = w.clock.now() - timedelta(days=30)
    for index, status in enumerate(("applied", "rejected", "pending")):
        meta = {"status": status, "closed_at": f"2026-12-0{index + 1}T10:00:00"}
        w.fs.write_text(f"{w.deps.paths.staged}/i{index}/item.json", json.dumps(meta))
    housekeeping.run(w.deps)
    assert w.fs.is_file(f"{w.deps.paths.digests}/queued.md")
    assert not w.fs.is_file(f"{w.deps.paths.digests}/gone.md")
    left = set(w.fs.list_dir(w.deps.paths.staged))
    assert left == {"i1", "i2"}  # the oldest closed one went, the pending one stays


def test_the_reviewed_list_keeps_only_the_newest_rows() -> None:
    w = make_world("[review]\nreviewed_max = 2\n")
    for index in range(4):
        row = queue_session(w, session=f"s{index}")
        queueing.mark_done(w.deps, row, "ok")
    assert [r["session_id"] for r in w.queue.reviewed()] == ["s2", "s3"]


def test_a_stuck_review_is_named_in_the_session_notice() -> None:
    w = make_world()
    queue_session(w)
    queueing.defer(w.deps, "s1", "limit")
    shown = str(notice.session_start(w.deps, START)["systemMessage"])
    assert "wait because of a usage or rate limit" in shown
