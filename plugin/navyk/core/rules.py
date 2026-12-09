# SPDX-License-Identifier: MIT
"""Helpful and harmful votes per skill rule. A rule keeps its votes while its wording stays."""

import hashlib
import re
from collections.abc import Iterable, Mapping
from typing import Any

VERDICTS = ("helpful", "harmful")
_RULE_MAX = 300
_EVIDENCE_MAX = 300
_SESSIONS_MAX = 20

type Stats = dict[str, dict[str, dict[str, Any]]]


def rule_key(rule: str) -> str:
    normalised = re.sub(r"\s+", " ", rule.strip().lower())
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()[:16]


def record(stats: Stats, votes: Iterable[Mapping[str, Any]], now: str, session: str = "") -> int:
    """Adds the valid votes to the stats and returns how many counted.

    A harmful vote with evidence also notes its session, so probation counts distinct sessions.
    """
    counted = 0
    for vote in votes:
        verdict, skill, rule = (
            vote.get("verdict"),
            str(vote.get("skill") or ""),
            str(vote.get("rule") or ""),
        )
        if verdict not in VERDICTS or not skill or not rule:
            continue
        entry = stats.setdefault(skill, {}).setdefault(
            rule_key(rule), {"rule": rule[:_RULE_MAX], "helpful": 0, "harmful": 0}
        )
        entry[str(verdict)] += 1
        entry["last"] = now
        if verdict == "harmful" and vote.get("evidence"):
            entry["last_harm"] = str(vote["evidence"])[:_EVIDENCE_MAX]
            sessions = entry.setdefault("harm_sessions", [])
            if session and session not in sessions:
                sessions.append(session)
                del sessions[:-_SESSIONS_MAX]
        counted += 1
    return counted


def harmful_rules(stats: Stats, minimum: int) -> list[dict[str, Any]]:
    """Rules with at least `minimum` harmful votes and more harmful than helpful, worst first."""
    rows = [
        {"skill": skill, "key": key, **entry}
        for skill, rules in stats.items()
        for key, entry in rules.items()
        if entry["harmful"] >= minimum and entry["harmful"] > entry["helpful"]
    ]
    return sorted(rows, key=lambda r: r["harmful"] - r["helpful"], reverse=True)
