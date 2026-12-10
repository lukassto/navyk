# SPDX-License-Identifier: MIT
"""What an eval result means for a new skill, and what each eval policy does about it."""

from typing import Any

KEEP = "keep"
NO_GAIN = "no-gain"
NEGATIVE = "negative"
INCONCLUSIVE = "inconclusive"
UNKNOWN = "unknown"


def parse_report(report: dict[str, Any]) -> dict[str, Any]:
    aggregates = report.get("aggregates") or {}
    return {
        "score": aggregates.get("overallScore"),
        "delta": aggregates.get("meanDelta"),
        "partial": bool(report.get("partial", False)),
    }


def verdict(result: dict[str, Any]) -> str:
    """Classifies a result.

    keep: better with the skill. no-gain: passed, but not better. negative: passed, but worse
    with the skill. inconclusive: nothing passed even with the skill, so the case itself is
    broken and must not count against the skill.
    """
    delta, score = result.get("delta"), result.get("score")
    if delta is None or result.get("partial"):
        return UNKNOWN
    if delta > 0:
        return KEEP
    if not score:
        return INCONCLUSIVE
    return NEGATIVE if delta < 0 else NO_GAIN


def should_archive(policy: str, outcome: str) -> bool:
    """Lenient archives only a skill that made the answer worse, strict all not proven to help.

    A read-only eval cannot show the gain of a rule the model finds in the project anyway, so a
    tie says little about a useful skill. Only a measured loss counts against it under lenient.
    """
    return (policy == "lenient" and outcome == NEGATIVE) or (policy == "strict" and outcome != KEEP)
