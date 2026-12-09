# SPDX-License-Identifier: MIT
"""The prompt text carries the quality rules. A reworded file must keep these sections."""

import re

import pytest

from navyk.app.prompts import curate_prompt, review_prompt
from navyk.core.models import QueueRow
from tests.fakes.world import PLUGIN, make_world

REVIEWER = (PLUGIN / "agents/skill-reviewer.md").read_text(encoding="utf-8")
CURATOR = (PLUGIN / "agents/skill-curator.md").read_text(encoding="utf-8")


def _headings(text: str) -> set[str]:
    return set(re.findall(r"^## (.+)$", text, re.MULTILINE))


def test_the_reviewer_has_the_quality_sections() -> None:
    assert {"Do not capture", "Shape of a lesson", "Smallest change first"} <= _headings(REVIEWER)


@pytest.mark.parametrize(
    "phrase",
    [
        "one-off setup problem",
        "does not work",
        "transient error",
        "unresolved",
        "frustration",
        "One fact lives in one place",
        "class of problem",
        "Use when",
    ],
)
def test_the_do_not_capture_list_and_the_shape_rules_name_each_point(phrase: str) -> None:
    assert phrase in REVIEWER


def test_the_curator_reads_usage_signals_and_prefers_the_umbrella() -> None:
    assert "Usage signals" in _headings(CURATOR)
    assert "reused_after_patch" in CURATOR
    assert "One fact lives in one place" in CURATOR


def test_both_prompts_carry_the_quality_bar() -> None:
    w = make_world()
    row = QueueRow("s1", "/work/project", "/t.jsonl", 20, "2026-12-01T00:00:00+00:00")
    review = review_prompt(w.deps, row, "/d.md", "/drafts")
    assert "Do not capture" in review
    assert "near-duplicate" in review
    assert "when to use it" in review
    curate = curate_prompt(w.deps, "/work/project", "/inv.md", "/drafts")
    assert "usage signals" in curate
    assert "{rules}" not in review + curate
