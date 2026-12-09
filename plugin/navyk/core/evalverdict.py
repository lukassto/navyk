# SPDX-License-Identifier: MIT
"""What an eval result means for a new skill, and what each eval policy does about it."""

from typing import Any

KEEP = "keep"
NO_GAIN = "no-gain"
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

    keep: better with the skill. no-gain: passed, but not better. inconclusive: nothing passed
    even with the skill, so the case itself is broken and must not count against the skill.
    """
    delta, score = result.get("delta"), result.get("score")
    if delta is None or result.get("partial"):
        return UNKNOWN
    if delta > 0:
        return KEEP
    return NO_GAIN if score else INCONCLUSIVE


def should_archive(policy: str, outcome: str) -> bool:
    """Lenient archives proven no-gain skills, strict archives everything not proven to help."""
    return (policy == "lenient" and outcome == NO_GAIN) or (policy == "strict" and outcome != KEEP)
