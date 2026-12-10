# SPDX-License-Identifier: MIT
"""The skills listing is read-only and agrees with what the archive pass does."""

import json

from navyk.app import curator
from navyk.app.skills_view import survey
from navyk.core.skillview import ACTIVE, ARCHIVE_NEXT, STALE
from navyk.entry.format import skills_json, skills_text
from tests.fakes.scenes import SKILLS, add_skill
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

BASE = "/state/projects/-work-project"


def _library(w: World) -> None:
    add_skill(w, "unused")  # agent-made, old, idle: archived
    add_skill(w, "mine", origin="")  # hand-written: only reported
    add_skill(w, "pinned-one", extra="pinned: true\n")
    add_skill(w, "fresh", extra="")
    w.fs.write_text(
        f"{SKILLS}/fresh/SKILL.md",
        w.fs.files[f"{SKILLS}/fresh/SKILL.md"].replace("2026-01-01", "2026-12-07"),
    )
    w.fs.write_text(f"{SKILLS}/flat.md", "x")
    for index in range(40):
        w.fs.write_text(
            f"{BASE}/s{index}.jsonl",
            Transcript().user("go", f"2026-11-{index % 28 + 1:02d}T00:00:00Z").text(),
        )


def test_every_status_and_the_reason_a_skill_is_kept() -> None:
    w = make_world()
    _library(w)
    found = survey(w.deps, PROJECT)
    rows = {r.name: r for r in found.rows}
    assert set(rows) == {"unused", "mine", "pinned-one", "fresh"}
    assert rows["unused"].status == ARCHIVE_NEXT
    assert (rows["mine"].status, rows["mine"].held_by) == (STALE, "hand-written")
    assert rows["pinned-one"].held_by == "pinned"
    assert (rows["fresh"].status, rows["fresh"].held_by) == (ACTIVE, "")
    assert rows["unused"].days_idle == 341
    assert rows["unused"].sessions_idle == 40
    assert found.would_archive == ("unused",)


def test_the_listing_changes_nothing_and_matches_the_archive_pass() -> None:
    w = make_world()
    _library(w)
    before = dict(w.fs.files)
    found = survey(w.deps, PROJECT)
    assert w.fs.files == before
    assert w.ledger.rows == []
    lines = curator.archive_pass(w.deps, PROJECT)
    archived = [name for name in found.would_archive if f"archived {name}" in " ".join(lines)]
    reported = [name for name in found.would_report if f"stale {name}" in " ".join(lines)]
    assert archived == list(found.would_archive)
    assert reported == list(found.would_report)


def test_text_and_json_output() -> None:
    w = make_world()
    _library(w)
    found = survey(w.deps, PROJECT)
    text = skills_text(w.deps.catalog, found)
    assert (
        "unused  agent-made  will be archived next pass  used 0x  idle 341 days, 40 sessions"
        in text
    )
    assert "mine  hand-written  stale" in text
    assert "kept because it is hand-written" in text
    assert "pinned-one  agent-made (pinned)" in text
    assert "would archive 1 and report 2 as stale" in text
    document = json.loads(skills_json(found, PROJECT))
    assert document["pass"] == {
        "auto_archive": True,
        "archive": ["unused"],
        "review": [],
        "report_stale": ["mine", "pinned-one"],
    }
    assert document["skills"][0]["name"] == "fresh"


def test_no_skills_unknown_idle_and_auto_archive_off() -> None:
    w = make_world("[curator]\nauto_archive = false\n")
    assert skills_text(w.deps.catalog, survey(w.deps, PROJECT)) == "This project has no skills.\n"
    w.fs.write_text(f"{SKILLS}/odd/SKILL.md", "---\nname: odd\ndescription: x\n---\nbody\n")
    found = survey(w.deps, PROJECT)
    assert found.rows[0].days_idle is None
    text = skills_text(w.deps.catalog, found)
    assert "idle unknown" in text
    assert "Automatic archiving is off" in text


def test_the_listing_shows_the_eval_verdict_of_a_skill_that_was_kept() -> None:
    w = make_world()
    add_skill(w, "lint-first")
    w.ledger.rows.append(
        {"action": "eval", "label": "lint-first", "project": PROJECT, "verdict": "no-gain"}
    )
    found = survey(w.deps, PROJECT)
    assert found.rows[0].eval_verdict == "no-gain"
    assert "  eval: no gain, kept" in skills_text(w.deps.catalog, found)
    w.ledger.rows[-1]["verdict"] = "keep"
    assert "  eval: helps" in skills_text(w.deps.catalog, survey(w.deps, PROJECT))
    w.ledger.rows[-1]["verdict"] = "unknown"
    assert "eval:" not in skills_text(w.deps.catalog, survey(w.deps, PROJECT))
