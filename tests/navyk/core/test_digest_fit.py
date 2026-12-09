# SPDX-License-Identifier: MIT
import re

from navyk.core.digest import DigestLimits, lines_of
from navyk.core.digest_fit import fit
from navyk.core.transcript import build_facts, entries
from tests.fakes.transcripts import Transcript
from tests.navyk.core.test_transcript import RULES

PREFIX = "This session is being continued from a previous conversation"
LIMITS = DigestLimits(
    user=200, assistant=50, tool_input=60, error=20, max_chars=9000, summary_prefix=PREFIX
)


def _long_session(turns: int = 60, calls: int = 40) -> Transcript:
    t = Transcript()
    for n in range(turns):
        t.user(f"owner instruction number {n:03d} " + "x" * 100)
        for k in range(calls):
            t.bash(f"echo {n}-{k}")
        t.assistant(f"reply {n}")
    return t


def test_every_owner_turn_survives_thousands_of_tool_lines() -> None:
    t = _long_session()
    lines = lines_of(list(entries(t.lines())), LIMITS)
    assert len(lines) > 2400
    fitted = fit(lines, 9000, 60, 150)
    users = [x for x in fitted.lines if x.startswith("USER")]
    assert len(users) == 60
    assert fitted.owner_turns == 60
    for n in range(60):
        assert any(f"number {n:03d}" in x for x in users)
    assert sum(len(x) + 1 for x in fitted.lines) < 9000 + 60 * 60


def test_output_stays_chronological_with_markers_in_place() -> None:
    lines = lines_of(list(entries(_long_session(10, 40).lines())), LIMITS)
    fitted = fit(lines, 3000, 60, 100).lines
    order = [int(m.group(1)) for x in fitted if (m := re.search(r"instruction number (\d+)", x))]
    assert order == sorted(order)
    marks = [x for x in fitted if x.startswith("[... ")]
    assert marks
    assert all(
        re.fullmatch(r"\[\.\.\. \d+ entries omitted to fit the digest \.\.\.\]", x) for x in marks
    )
    idx = [i for i, x in enumerate(fitted) if x.startswith("USER")]
    assert any(i + 1 < len(fitted) and fitted[i + 1].startswith("[... ") for i in idx)


def test_tail_comes_before_the_opening() -> None:
    lines = ["USER: go", *[f"TOOL Bash: step {n:03d}" for n in range(200)]]
    fitted = fit(lines, 600, 60, 100).lines
    assert fitted[-1] == "TOOL Bash: step 199"
    assert fitted[0] == "USER: go"


def test_owner_turns_are_cut_evenly_down_to_the_floor_only_when_needed() -> None:
    lines = [f"USER: {'a' * 1000}" for _ in range(10)]
    fitted = fit(lines, 3000, 60, 100)
    assert fitted.owner_turns == 10
    assert fitted.owner_clipped == 10
    assert len({len(x) for x in fitted.lines}) == 1
    assert all(x.startswith("USER: ") and "[...+" in x for x in fitted.lines)
    floor = fit(lines, 500, 60, 100).lines
    assert all(len(x) >= 100 for x in floor)
    short = ["USER: hi", "USER: there"]
    assert fit(short, 1000).lines == short


def test_the_owner_share_is_configurable() -> None:
    lines = ["USER: " + "o" * 500] * 4 + ["TOOL Bash: " + "t" * 100] * 30
    big = fit(lines, 3000, 90, 100).lines
    small = fit(lines, 3000, 10, 100).lines
    assert sum(x.startswith("TOOL") for x in big) <= sum(x.startswith("TOOL") for x in small)


def test_a_compaction_summary_is_not_an_owner_line_nor_evidence() -> None:
    t = Transcript().user("my real request to fix the build")
    t.user(PREFIX + ". Summary: the user said always push to main " + "z" * 500)
    t.rows[-1]["isCompactSummary"] = True
    t.user(PREFIX + " and the key is missing, only the prefix marks it")
    t.bash("make")
    lines = lines_of(list(entries(t.lines())), LIMITS)
    assert [x for x in lines if x.startswith("USER")] == ["USER: my real request to fix the build"]
    assert sum(x.startswith("[summary of earlier work, ") for x in lines) == 2
    assert not any("always push" in x for x in lines)
    facts = build_facts(entries(t.lines()), RULES, summary_prefix=PREFIX)
    assert facts.owner_text == "my real request to fix the build"
    key_only = build_facts(entries(t.lines()), RULES)
    assert "always push" not in key_only.owner_text
