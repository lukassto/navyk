# SPDX-License-Identifier: MIT
"""The curator dry run changes nothing, and every pass leaves one report row in the ledger."""

import argparse
import io
import json

from navyk.app import curator, curator_dry, curator_report
from navyk.core.codes import ErrorCode
from navyk.core.result import Ok
from navyk.entry import background, cli, log_cli
from navyk.ports.reviewer import ReviewRequest
from tests.fakes.scenes import SKILLS, add_skill
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

BASE = "/state/projects/-work-project"
DRAFTS = "/state/navyk/drafts/curate--work-project"


def _old_library(w: World) -> None:
    add_skill(w, "unused")
    add_skill(w, "also-unused")
    add_skill(w, "mine", origin="")
    for index in range(40):
        w.fs.write_text(
            f"{BASE}/s{index}.jsonl",
            Transcript().user("go", f"2026-11-{index % 28 + 1:02d}T00:00:00Z").text(),
        )


def _draft(w: World, **fields: object) -> None:
    w.fs.write_text(f"{DRAFTS}/01.json", json.dumps(fields))


def test_a_dry_run_writes_nothing_and_says_what_would_happen() -> None:
    w = make_world()
    _old_library(w)
    _draft(w, kind="archive", skill="also-unused", reason="covered")
    before = (dict(w.fs.files), list(w.ledger.rows), len(w.snapshots.__dict__))
    lines = curator_dry.dry_run(w.deps, PROJECT)
    assert (dict(w.fs.files), list(w.ledger.rows), len(w.snapshots.__dict__)) == before
    assert lines[0] == "Dry run, nothing is changed."
    assert "would archive unused: unused for the archive limits" in lines
    assert "would report mine as stale: unused past the stale limit" in lines
    assert "archive also-unused: the writer can plan it" in lines
    assert w.fs.is_file(f"{SKILLS}/unused/SKILL.md")
    assert w.reviewer.requests == []


def test_a_dry_run_names_a_merge_and_a_draft_the_writer_would_refuse() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    _draft(w, kind="archive", skill="ghost")
    w.fs.write_text(f"{DRAFTS}/02.json", "not json")
    lines = curator_dry.dry_run(w.deps, PROJECT)
    refusal = f"archive ghost: the writer would refuse it ({ErrorCode.SKILL_MISSING})"
    assert refusal in lines
    assert any(ErrorCode.PROPOSAL_INVALID in line for line in lines)
    assert w.fs.is_file(f"{DRAFTS}/02.json")


def test_a_merge_draft_lists_its_sources() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    _draft(
        w,
        kind="create",
        skill="umbrella",
        text="---\nname: umbrella\ndescription: Use when a or b.\n---\n# U\n1. Do it.\n",
        from_skills=["a", "b"],
    )
    lines = curator_dry.dry_run(w.deps, PROJECT)
    assert "create umbrella (from a, b): the writer can plan it" in lines


def test_an_empty_library_has_nothing_to_do() -> None:
    w = make_world()
    assert curator_dry.dry_run(w.deps, PROJECT)[1].startswith("The archive pass would change")


def test_the_dry_run_flag_needs_no_owner_code() -> None:
    w = make_world()
    _old_library(w)
    out = _cli(w, "apply-curator", "--dry-run")
    assert "would archive unused" in out
    assert w.fs.is_file(f"{SKILLS}/unused/SKILL.md")
    assert w.ledger.rows == []


def _cli(w: World, *argv: str) -> str:
    parser, table = cli._parser()
    args = parser.parse_args(list(argv))
    buffer = io.StringIO()
    assert cli._owner_gate(w.deps, args) is None
    done = table[args.command](w.deps, args, buffer)
    assert isinstance(done, Ok)
    return buffer.getvalue()


def test_the_archive_pass_returns_names_only_for_the_report() -> None:
    w = make_world()
    _old_library(w)
    run = curator.run_archive(w.deps, PROJECT)
    assert run.seen == 3
    assert set(run.archived) == {"unused", "also-unused"}
    assert run.stale == ("mine",)


def test_a_pass_writes_one_report_row_that_navyk_log_shows() -> None:
    w = make_world()
    _old_library(w)
    run = curator.run_archive(w.deps, PROJECT)
    first = w.deps.ledger.next_id()
    curator_report.record(w.deps, PROJECT, run, first)
    row = w.ledger.rows[-1]
    assert row["action"] == "curate"
    assert (row["seen"], row["kept"], row["merged"]) == (3, 1, [])
    assert row["reasons"]["unused"] == "curator.reason_idle"
    assert row["reasons"]["mine"] == "curator.reason_stale"
    assert "skill text" not in json.dumps(row)
    w.fs.files[w.deps.paths.ledger] = json.dumps(row) + "\n"
    args = argparse.Namespace(since="", session="", kind="", limit=0, json=False)
    out = io.StringIO()
    assert isinstance(log_cli.run(w.deps, args, out), Ok)
    text = out.getvalue()
    assert "curator pass: 3 skills seen, archived 2, merged 0, flagged 0, kept 1" in text
    assert "unused" in text


def test_skills_archived_by_the_merge_step_count_as_merged() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    w.reviewer.present = True

    def script(request: ReviewRequest) -> None:
        folder = request.prompt.split("write draft files into ")[1].split(".")[0]
        w.fs.write_text(f"{folder}/01.json", json.dumps({"kind": "archive", "skill": "b"}))

    w.reviewer.script = script
    first = w.deps.ledger.next_id()
    assert curator.consolidate(w.deps, PROJECT) == Ok(1)
    run = curator.run_archive(w.deps, PROJECT)
    curator_report.record(w.deps, PROJECT, run, first)
    row = w.ledger.rows[-1]
    assert row["merged"] == ["b"]
    assert row["reasons"]["b"] == "curator.reason_merged"
    assert (row["seen"], row["kept"]) == (1, 0)


def test_applying_curator_drafts_by_hand_records_a_row_too() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    _draft(w, kind="archive", skill="b")
    assert curator_report.apply_by_hand(w.deps, PROJECT) == 1
    assert [r["action"] for r in w.ledger.rows] == ["archive", "curate"]
    assert w.ledger.rows[-1]["merged"] == ["b"]


def test_a_ledger_that_cannot_be_written_does_not_break_the_pass() -> None:
    w = make_world()
    add_skill(w, "a")
    w.ledger.fail = True
    run = curator.run_archive(w.deps, PROJECT)
    curator_report.record(w.deps, PROJECT, run, 1)
    assert w.ledger.rows == []


def test_the_weekly_background_pass_leaves_its_report_row() -> None:
    w = make_world()
    _old_library(w)
    assert background.curate_project(w.deps, PROJECT, io.StringIO()) == 0
    actions = [r["action"] for r in w.ledger.rows]
    assert actions.count("curate") == 1
    assert actions.count("archive") == 2
    report = next(r for r in w.ledger.rows if r["action"] == "curate")
    assert set(report["archived"]) == {"unused", "also-unused"}
