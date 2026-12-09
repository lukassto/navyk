# SPDX-License-Identifier: MIT
"""Session-log shaped skills get warnings. The patterns come from the real defaults."""

import pytest

from navyk.app.rulesets import lint_limits, pattern_failure
from navyk.core.lint import LintLimits, lint_skill
from navyk.core.lint_shape import ShapeRules, shape_findings
from tests.fakes.world import catalog, load_settings

HEAD = "---\nname: deploy\ndescription: Deploys the app. Use when releasing.\n---\n"


def _rules(body: str, limits: LintLimits | None = None) -> dict[str, str]:
    limits = limits or lint_limits(load_settings(), catalog())
    found = lint_skill("deploy", HEAD + body, ("SKILL.md",), limits)
    return {f.rule: f.level for f in found}


@pytest.mark.parametrize(
    "body",
    [
        "# Deploy\nToday the build failed, so we pinned the version.\n",
        "# Deploy\nThis session showed that the cache is stale.\n",
        "# Deploy\nOn 2026-12-01 the runner was replaced.\n",
    ],
)
def test_references_to_the_day_or_session_warn(body: str) -> None:
    assert _rules(body)["session-reference"] == "warn"


@pytest.mark.parametrize(
    "body",
    [
        "# Deploy\nSeen in session 3f2a9c1b77.\n",
        "# Deploy\nSession 123e4567-e89b-12d3-a456-426614174000 hit it.\n",
    ],
)
def test_session_ids_warn(body: str) -> None:
    assert _rules(body)["session-id"] == "warn"


@pytest.mark.parametrize(
    "body",
    [
        "# Deploy\nThe linter does not work with this config.\n",
        "# Deploy\nDocker is not supported here.\n",
        "# Deploy\nThe proxy never works behind the VPN.\n",
        "# Deploy\nThe tool doesn't support monorepos.\n",
    ],
)
def test_negative_claims_about_tools_warn(body: str) -> None:
    assert _rules(body)["negative-claim"] == "warn"


def test_class_level_rules_and_imperatives_stay_clean() -> None:
    body = "# Deploy\n1. Run the build.\n2. Do not run it as root: the cache folder is shared.\n"
    assert _rules(body) == {}


def test_code_blocks_are_not_read_as_prose() -> None:
    body = "# Deploy\n```\necho today does not work\n```\n"
    assert _rules(body) == {}


def test_the_checks_can_be_switched_off() -> None:
    off = lint_limits(load_settings("[lint]\nsession_log_hits_min = 0\n"), catalog())
    assert _rules("# Deploy\nToday it does not work.\n", off) == {}


def test_the_hit_threshold_is_configurable() -> None:
    strict = lint_limits(load_settings("[lint]\nsession_log_hits_min = 2\n"), catalog())
    assert _rules("# Deploy\nToday it broke.\n", strict) == {}
    assert "session-reference" in _rules("# Deploy\nToday it broke, yesterday too.\n", strict)


def test_messages_come_from_the_catalog_with_the_count() -> None:
    limits = lint_limits(load_settings(), catalog())
    found = lint_skill("deploy", HEAD + "# D\nToday, yesterday.\n", ("SKILL.md",), limits)
    texts = [f.message for f in found if f.rule == "session-reference"]
    assert texts
    assert texts[0].startswith("2 reference(s)")


def test_a_bad_pattern_is_refused_at_load() -> None:
    bad = load_settings('[lint]\nnegative_claim_patterns = ["("]\n')
    assert pattern_failure(bad) is not None
    assert pattern_failure(load_settings()) is None


def test_no_rules_no_findings() -> None:
    assert shape_findings("today", ShapeRules()) == []
