# SPDX-License-Identifier: MIT
"""One proposal from judgement to ledger: refuse, stage for the owner, or apply."""

from collections.abc import Mapping
from dataclasses import dataclass, replace

from navyk.app import problems, seen, staging
from navyk.app.baseline import before_text
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.planning import prepare
from navyk.app.rulesets import judge_rules
from navyk.core.codes import ErrorCode
from navyk.core.judge import JudgeRules, Verdict, composed_reasons, judge
from navyk.core.models import TAINTED, Proposal, Provenance, SessionFacts
from navyk.core.overlap import copies
from navyk.core.plan import Plan
from navyk.core.problem import GIVEN_UP
from navyk.core.result import Err, Failure, Ok, Result, err


@dataclass(frozen=True)
class Context:
    """What a proposal is judged against: its project, origin and the session's facts."""

    project: str
    prov: Provenance
    facts: SessionFacts | None
    ground: str
    tainted_skills: frozenset[str] = frozenset()  # curator: skills whose own provenance is tainted
    tainted_text: str = ""  # curator: the text of those skills, to see what a draft copies
    seals: Mapping[str, str] | None = None  # fingerprints of the skill texts the pass was shown


@dataclass(frozen=True)
class Outcome:
    status: str  # applied, staged or rejected
    label: str
    ledger_id: int = 0
    staged_id: str = ""
    failure: Failure | None = None


def _reject(deps: Deps, p: Proposal, ctx: Context, failure: Failure) -> Outcome:
    ledger_id = deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "reject",
            "label": p.skill,
            "kind": p.kind,
            "project": ctx.project,
            "provenance": ctx.prov.taint,
            "session": ctx.prov.session,
            "source": ctx.prov.source,
            "code": str(failure.code),
            "params": dict(failure.params),
        }
    )
    problems.record(
        deps,
        "review",
        failure,
        session=ctx.prov.session,
        subject=p.skill,
        outcome=GIVEN_UP,
    )
    return Outcome("rejected", p.skill, ledger_id, failure=failure)


def _inherit_taint(p: Proposal, ctx: Context) -> Provenance:
    """A change that touches, merges or copies from a tainted skill is tainted itself.

    The model names its sources in `from_skills`, so the text is compared as well.
    """
    touched = {p.skill, *p.from_skills}
    named = bool(touched & ctx.tainted_skills)
    copied = any(copies(text, ctx.tainted_text) for text in p.written_text())
    if ctx.prov.tainted or not (named or copied):
        return ctx.prov
    return replace(ctx.prov, taint=TAINTED)


def _stage(
    deps: Deps, p: Proposal, plan: Plan, ctx: Context, reasons: tuple[str, ...]
) -> Result[Outcome]:
    item = staging.stage(deps, p, plan, ctx.project, ctx.prov, reasons)
    if not isinstance(item, Ok):
        return item
    ledger_id = deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "stage",
            "label": p.skill,
            "kind": p.kind,
            "project": ctx.project,
            "provenance": ctx.prov.taint,
            "session": ctx.prov.session,
            "source": ctx.prov.source,
            "staged": item.value,
            "reasons": list(reasons),
        }
    )
    return Ok(Outcome("staged", p.skill, ledger_id, staged_id=item.value))


def _apply(deps: Deps, p: Proposal, plan: Plan, ctx: Context) -> Result[Outcome]:
    evidence = tuple(e.text for e in p.evidence)
    done = commit(deps, plan, CommitMeta(ctx.project, ctx.prov, evidence))
    return Ok(Outcome("applied", p.skill, done.value)) if isinstance(done, Ok) else done


def _hold_reasons(
    deps: Deps, p: Proposal, ctx: Context, judged: tuple[Verdict, Plan, JudgeRules]
) -> Result[tuple[str, ...]]:
    """Refuses a change to an unread skill, else why it waits for the owner, if it does."""
    verdict, plan, rules = judged
    unread = seen.check(deps, ctx.project, p, ctx.seals)
    if unread:
        return unread
    composed = composed_reasons([(w.text, w.before) for w in plan.writes], rules)
    if not isinstance(composed, Ok):
        return composed
    return Ok(tuple(dict.fromkeys((*verdict.reasons, *composed.value))))


def _scope_refused(deps: Deps, p: Proposal) -> Err | None:
    """A skill in the user scope reaches every project, so only an approved write may land there.

    With approval off a proposal would be applied unstaged, and a tainted one would be staged by
    the judge only. Both are refused here, before any file is planned.
    """
    s = deps.settings
    if p.kind == "memory" or s.string("skills.scope") != "user":
        return None
    return None if s.string("policy.approval") == "on" else err(ErrorCode.SCOPE_APPROVAL)


def _judged(deps: Deps, p: Proposal, ctx: Context) -> Result[tuple[Verdict, JudgeRules]]:
    refused = _scope_refused(deps, p)
    if refused:
        return refused
    rules = judge_rules(deps.settings)
    if not isinstance(rules, Ok):
        return rules
    verdict = judge(
        p, ctx.prov, ctx.facts, ctx.ground, rules.value, before_text(deps, ctx.project, p)
    )
    return Ok((verdict.value, rules.value)) if isinstance(verdict, Ok) else verdict


def _decide(deps: Deps, p: Proposal, ctx: Context) -> Result[Outcome]:
    judged = _judged(deps, p, ctx)
    if not isinstance(judged, Ok):
        return judged
    verdict, rules = judged.value
    planned = prepare(deps, ctx.project, p, ctx.prov)
    if not isinstance(planned, Ok):
        return planned
    held = _hold_reasons(deps, p, ctx, (verdict, planned.value, rules))
    if not isinstance(held, Ok):
        return held
    if held.value:
        return _stage(deps, p, planned.value, ctx, held.value)
    return _apply(deps, p, planned.value, ctx)


def process(deps: Deps, p: Proposal, base: Context) -> Outcome:
    """Every proposal ends in exactly one ledger entry: applied, staged or refused."""
    ctx = replace(base, prov=_inherit_taint(p, base))
    decided = _decide(deps, p, ctx)
    return decided.value if isinstance(decided, Ok) else _reject(deps, p, ctx, decided.failure)
