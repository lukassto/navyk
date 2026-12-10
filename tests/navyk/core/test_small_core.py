# SPDX-License-Identifier: MIT
"""Patching, plans, usage, eval verdicts, the setup file and results."""

from navyk.core import evalverdict
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from navyk.core.patching import apply_patch, unified_diff
from navyk.core.plan import FileWrite, Plan, render_diff
from navyk.core.pyversion import parse_floor, show
from navyk.core.result import Err, Ok, err
from navyk.core.setupfile import commented_defaults
from navyk.core.usage import skill_hits, start_date
from tests.fakes.transcripts import Transcript


def test_patch_needs_exactly_one_match() -> None:
    assert apply_patch("a b c", "b", "X") == Ok("a X c")
    none = apply_patch("a b c", "z", "X")
    many = apply_patch("a a", "a", "X")
    empty = apply_patch("a", "", "X")
    assert isinstance(none, Err)
    assert none.failure.code is ErrorCode.PATCH_NO_MATCH
    assert isinstance(many, Err)
    assert many.failure.code is ErrorCode.PATCH_AMBIGUOUS
    assert isinstance(empty, Err)


def test_diff_of_a_new_and_a_changed_file() -> None:
    assert "/dev/null" in unified_diff("f", None, "x\n")
    assert "-old" in unified_diff("f", "old\n", "new\n")


def test_render_diff_shows_writes_and_moves() -> None:
    plan = Plan(
        "patch", "s", "/t", "/r", "/a", (FileWrite("/t", "new\n", "old\n"),), moves=(("/x", "/y"),)
    )
    text = render_diff(plan)
    assert "+new" in text
    assert "move /x -> /y" in text


def test_eval_verdicts_and_policies() -> None:
    assert evalverdict.verdict({"delta": 0.5, "score": 1}) == "keep"
    assert evalverdict.verdict({"delta": 0, "score": 1}) == "no-gain"
    assert evalverdict.verdict({"delta": 0, "score": 0}) == "inconclusive"
    assert evalverdict.verdict({"delta": -0.5, "score": 1}) == "negative"
    assert evalverdict.verdict({"delta": -0.5, "score": 0}) == "inconclusive"
    assert evalverdict.verdict({"delta": None}) == "unknown"
    assert evalverdict.verdict({"delta": 1, "partial": True}) == "unknown"
    assert evalverdict.parse_report(
        {"aggregates": {"overallScore": 1, "meanDelta": 2}, "partial": False}
    ) == {
        "score": 1,
        "delta": 2,
        "partial": False,
    }
    assert not evalverdict.should_archive("lenient", "no-gain")
    assert not evalverdict.should_archive("lenient", "inconclusive")
    assert evalverdict.should_archive("lenient", "negative")
    assert evalverdict.should_archive("strict", "no-gain")
    assert not evalverdict.should_archive("lenient", "unknown")
    assert evalverdict.should_archive("strict", "unknown")
    assert not evalverdict.should_archive("strict", "keep")
    assert not evalverdict.should_archive("off", "no-gain")


def test_setup_file_comments_every_setting() -> None:
    text = commented_defaults("# doc\n[a]\n# why\nkey = 1\n\n", "head one\nhead two")
    lines = text.splitlines()
    assert lines[0] == "# head one"
    assert "# [a]" in lines
    assert "# key = 1" in lines
    assert "# why" in lines
    assert all(line.startswith("#") or not line for line in lines)


def test_usage_reads_skill_calls_reads_and_commands() -> None:
    t = Transcript().user(
        "<command-name>/navyk:skill-review</command-name>", "2026-12-02T00:00:00Z"
    )
    t.tool("Skill", {"skill": "plug:deploy"}).tool(
        "Read", {"file_path": "/p/.claude/skills/build/SKILL.md"}
    )
    t.tool("Read", {"file_path": "/p/.claude/skills/flat.md"}).tool(
        "Read", {"file_path": "/p/other.md"}
    )
    names = [name for name, _ in skill_hits(t.lines())]
    assert names == ["skill-review", "deploy", "build", "flat"]
    assert start_date(t.lines()) == "2026-12-02"
    assert start_date(["x"]) == ""


def test_queue_row_round_trip_and_tolerance() -> None:
    row = QueueRow("s", "/p", "/t", 5, "now", untrusted_sources=("WebFetch",), attempts=1)
    assert QueueRow.from_json(row.to_json()) == row
    assert QueueRow.from_json({"session_id": "s"}) is None


def test_err_stringifies_parameters() -> None:
    assert err(ErrorCode.SKILL_NAME, name=3).failure.params == {"name": "3"}


def test_the_python_floor_is_major_dot_minor() -> None:
    assert parse_floor("3.12\n") == Ok((3, 12))
    for bad in ("", "3", "3.12.1", "three.twelve"):
        parsed = parse_floor(bad)
        assert isinstance(parsed, Err)
        assert parsed.failure.code is ErrorCode.CONFIG_INVALID
    assert show((3, 9)) == "3.9"
