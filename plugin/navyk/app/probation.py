# SPDX-License-Identifier: MIT
"""The probation sweep: re-scan new agent-made skills, count harm signals, archive a harmful one.

It runs under the pass lock, at a session start and after each background pass. It uses no model
and a time budget. A skill goes through the normal writer path, so it is snapshotted, recorded in
the ledger with source `probation` and its reason codes, and never deleted: `navyk restore` brings
it back. Hand-written, pinned and locked skills are never touched.
"""

from dataclasses import dataclass, replace
from datetime import timedelta

from navyk.app import evals, lock
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills
from navyk.app.probation_signals import read_sessions, scan_reasons
from navyk.app.rule_votes import SkillVotes, skill_votes
from navyk.app.rulesets import probation_rules
from navyk.app.skill_plan import prepare_archive
from navyk.core import probation as rules_of
from navyk.core.curate import managed
from navyk.core.evalverdict import NEGATIVE
from navyk.core.models import Provenance, SkillInfo
from navyk.core.probation import Signals, Standing
from navyk.core.result import Ok

SOURCE = "probation"


@dataclass(frozen=True)
class Sweep:
    archived: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (skill, reason codes)
    flagged: tuple[tuple[str, tuple[str, ...]], ...] = ()  # found harmful, auto_archive is off
    proven: tuple[str, ...] = ()


def _kept_by_owner(entries: list[dict[str, object]], project: str, name: str) -> bool:
    """The owner restored the skill after probation archived it: the owner's word stands."""
    archived = restored = ""
    for e in entries:
        if e.get("project") != project or e.get("label") != name:
            continue
        if e.get("action") == "archive" and e.get("source") == SOURCE:
            archived = str(e.get("at"))
        elif e.get("action") == "restore":
            restored = str(e.get("at"))
    return bool(archived) and restored > archived


def vouched(deps: Deps, project: str, skills: list[SkillInfo]) -> tuple[set[str], set[str]]:
    """Names of proven skills, and names the owner restored. Both are by the ledger."""
    entries = deps.ledger.entries()
    marked = {
        str(e.get("label")): str(e.get("at"))
        for e in entries
        if e.get("action") == "proven" and e.get("project") == project
    }
    proven = {s.name for s in skills if s.name in marked and marked[s.name][:10] >= s.created[:10]}
    owner = {s.name for s in skills if _kept_by_owner(entries, project, s.name)}
    return proven | owner, owner


def standings(deps: Deps, project: str, skills: list[SkillInfo]) -> dict[str, Standing]:
    """The probation state of each skill, from its use count. Reads only."""
    rules = probation_rules(deps.settings)
    today = deps.clock.now().date()
    proven, _ = vouched(deps, project, skills)
    return {
        s.name: rules_of.standing(s, rules, today, proven=s.name in proven)
        for s in skills
        if not s.flat
    }


def _flag(deps: Deps, project: str, name: str, reasons: tuple[str, ...]) -> bool:
    """Records one finding per skill and reason set, so a session start does not repeat it."""
    same = [
        e
        for e in deps.ledger.entries()
        if e.get("action") == "probation_flag"
        and e.get("project") == project
        and e.get("label") == name
        and e.get("reasons") == list(reasons)
    ]
    if same:
        return False
    deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "probation_flag",
            "label": name,
            "project": project,
            "source": SOURCE,
            "reasons": list(reasons),
        }
    )
    return True


def _archive(deps: Deps, project: str, skill: SkillInfo, reasons: tuple[str, ...]) -> bool:
    planned = prepare_archive(deps, project, skill.name)
    if not isinstance(planned, Ok):
        return False
    meta = CommitMeta(project, Provenance(skill.provenance, "", SOURCE), reasons=reasons)
    return isinstance(commit(deps, planned.value, meta), Ok)


def _prove(deps: Deps, project: str, name: str) -> None:
    deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "proven",
            "label": name,
            "project": project,
            "source": SOURCE,
        }
    )


def sweep(deps: Deps, project: str) -> Sweep:
    """One bounded pass over the agent-made skills of the project. The caller holds the lock."""
    rules = probation_rules(deps.settings)
    if not rules.enabled:
        return Sweep()
    watched = [s for s in list_skills(deps, project) if managed(s)]
    _, owner = vouched(deps, project, watched)
    watched = [s for s in watched if s.name not in owner]
    if not watched:
        return Sweep()
    deadline = deps.clock.now() + timedelta(seconds=deps.settings.number("probation.sweep_seconds"))
    names = {s.name for s in watched}
    seen = read_sessions(deps, project, names, min(s.created[:10] for s in watched), deadline)
    scans, votes, verdicts = (
        scan_reasons(deps, watched),
        skill_votes(deps, project),
        evals.verdicts(deps, project),
    )
    proven, _ = vouched(deps, project, watched)
    today = deps.clock.now().date()
    archived: list[tuple[str, tuple[str, ...]]] = []
    flagged: list[tuple[str, tuple[str, ...]]] = []
    done: list[str] = []
    for skill in watched:
        if deps.clock.now() >= deadline:
            break
        item = replace(skill, uses=seen.uses.get(skill.name, 0))
        signals = Signals(
            scans.get(item.name, ()),
            len(votes.get(item.name, SkillVotes()).harm_sessions),
            verdicts.get(item.name) == NEGATIVE,
            seen.corrected.get(item.name, 0),
            seen.errored.get(item.name, 0),
        )
        now = rules_of.standing(item, rules, today, proven=item.name in proven)
        verdict = rules_of.decide(item, rules, now, signals)
        if verdict.action == rules_of.PROVE:
            _prove(deps, project, item.name)
            done.append(item.name)
        elif verdict.action == rules_of.ARCHIVE and rules.auto_archive:
            if _archive(deps, project, item, verdict.reasons):
                archived.append((item.name, verdict.reasons))
        elif verdict.action == rules_of.ARCHIVE and _flag(
            deps, project, item.name, verdict.reasons
        ):
            flagged.append((item.name, verdict.reasons))
    return Sweep(tuple(archived), tuple(flagged), tuple(done))


def run_locked(deps: Deps, project: str) -> Sweep:
    """The sweep under the pass lock. Another pass holding it means the next run does it."""
    if not probation_rules(deps.settings).enabled:
        return Sweep()
    taken = lock.acquire(deps, f"probation {project}")
    if not isinstance(taken, Ok):
        return Sweep()
    try:
        return sweep(deps, project)
    finally:
        lock.release(deps, taken.value)


def lines(deps: Deps, done: Sweep) -> list[str]:
    """One line per skill the sweep archived or flagged, with the reasons and how to restore."""
    msg = deps.catalog.msg
    out = [
        msg("probation.archived", name=n, reasons=rules_of.reasons_text(deps.catalog, r))
        for n, r in done.archived
    ]
    out += [
        msg("probation.flagged", name=n, reasons=rules_of.reasons_text(deps.catalog, r))
        for n, r in done.flagged
    ]
    return out
