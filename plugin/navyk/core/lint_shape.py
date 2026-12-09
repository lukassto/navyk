# SPDX-License-Identifier: MIT
"""Warnings for a skill that reads like the log of one session instead of a class-level lesson."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

SESSION_REFERENCE = "session-reference"
SESSION_ID = "session-id"
NEGATIVE_CLAIM = "negative-claim"


@dataclass(frozen=True)
class ShapeRules:
    """Compiled patterns per rule, the hit count that warns, and one message template per rule.

    A template holds `{count}`. The checks are off when `min_hits` is 0 or a rule has no pattern.
    """

    min_hits: int = 0
    patterns: Mapping[str, tuple[re.Pattern[str], ...]] = field(default_factory=dict)
    texts: Mapping[str, str] = field(default_factory=dict)


def shape_findings(prose: str, rules: ShapeRules) -> list[tuple[str, str]]:
    """(rule, message) for each pattern list that matches at least `min_hits` times."""
    if rules.min_hits <= 0:
        return []
    found: list[tuple[str, str]] = []
    for rule, compiled in rules.patterns.items():
        hits = sum(len(pattern.findall(prose)) for pattern in compiled)
        if hits >= rules.min_hits:
            found.append((rule, rules.texts.get(rule, "{count}").format(count=hits)))
    return found
