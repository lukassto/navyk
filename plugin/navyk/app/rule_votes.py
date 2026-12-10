# SPDX-License-Identifier: MIT
"""Helpful and harmful votes on skill rules: kept per skill, flagged after repeated harm."""

import json
from dataclasses import dataclass
from typing import Any

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.app.rulesets import judge_rules
from navyk.app.skill_plan import valid_name
from navyk.core import rules
from navyk.core.models import SessionFacts
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join, project_paths
from navyk.core.result import Ok
from navyk.core.scan import scan_text


def _load(deps: Deps) -> rules.Stats:
    if not deps.fs.is_file(deps.paths.rule_stats):
        return {}
    text = fsresult.read(deps.fs, deps.paths.rule_stats)
    try:
        data = json.loads(text.value) if isinstance(text, Ok) else {}
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _said(facts: SessionFacts) -> str:
    return " ".join("\n".join([facts.owner_text, facts.assistant_text, *facts.attempted]).split())


def _verified(deps: Deps, project: str, vote: dict[str, Any], facts: SessionFacts | None) -> bool:
    """A vote needs a real skill name, a rule that the skill holds and evidence from the session.

    Votes come from the reviewer, whose input can be poisoned: an unchecked vote could flag any
    good rule until the curator drops it. A curator pass has no session, so it casts no votes.
    """
    name = str(vote.get("skill") or "")
    if facts is None or not valid_name(deps, name):
        return False
    skill = join(project_paths(project, deps.settings).skill(name), "SKILL.md")
    text = fsresult.read(deps.fs, skill) if deps.fs.is_file(skill) else None
    rule = " ".join(str(vote.get("rule") or "").split())
    evidence = " ".join(str(vote.get("evidence") or "").split())
    if not isinstance(text, Ok) or not rule or rule not in " ".join(text.value.split()):
        return False
    return not evidence or evidence in _said(facts)


def record_votes(
    deps: Deps,
    project: str,
    votes: list[dict[str, Any]],
    facts: SessionFacts | None = None,
    session: str = "",
) -> int:
    """Counts the votes that check out and whose text is clean, as the curator sees the evidence."""
    if not deps.settings.flag("rules.counters"):
        return 0
    patterns = judge_rules(deps.settings)
    if not isinstance(patterns, Ok):
        return 0
    paths = project_paths(project, deps.settings, deps.env.home())
    keyed = [
        {**v, "skill": paths.skill(str(v.get("skill") or ""))}
        for v in votes
        if _verified(deps, project, v, facts)
        and scan_text(
            [str(v.get("rule") or ""), str(v.get("evidence") or "")], patterns.value.patterns
        ).clean
    ]
    stats = _load(deps)
    counted = rules.record(stats, keyed, deps.now_iso(), session)
    fsresult.write(deps.fs, deps.paths.rule_stats, json.dumps(stats, indent=1), PRIVATE_FILE)
    return counted


def flagged(deps: Deps, project: str) -> list[dict[str, Any]]:
    """Rules of this project that misled sessions at least `rules.harmful_votes_to_flag` times."""
    if not deps.settings.flag("rules.counters"):
        return []
    prefix = project_paths(project, deps.settings, deps.env.home()).skills
    found = rules.harmful_rules(_load(deps), deps.settings.number("rules.harmful_votes_to_flag"))
    return [row for row in found if str(row["skill"]).startswith(prefix)]


@dataclass(frozen=True)
class SkillVotes:
    helpful: int = 0
    harmful: int = 0
    harm_sessions: frozenset[str] = frozenset()  # sessions with a harmful vote and evidence


def skill_votes(deps: Deps, project: str) -> dict[str, SkillVotes]:
    """The votes of this project's skills added up per skill name."""
    if not deps.settings.flag("rules.counters"):
        return {}
    prefix = project_paths(project, deps.settings, deps.env.home()).skills.rstrip("/") + "/"
    found: dict[str, SkillVotes] = {}
    for path, rules_of in _load(deps).items():
        if not path.startswith(prefix):
            continue
        entries = list(rules_of.values())
        found[path.removeprefix(prefix)] = SkillVotes(
            sum(int(e.get("helpful", 0)) for e in entries),
            sum(int(e.get("harmful", 0)) for e in entries),
            frozenset(str(s) for e in entries for s in e.get("harm_sessions", [])),
        )
    return found
