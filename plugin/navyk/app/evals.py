# SPDX-License-Identifier: MIT
"""Evals of new skills: run the cases with and without the skill, then apply the eval policy."""

from collections.abc import Callable

from navyk.app import problems
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.skill_plan import prepare_archive
from navyk.core.codes import ErrorCode
from navyk.core.evalverdict import UNKNOWN, should_archive
from navyk.core.models import Provenance
from navyk.core.paths import parent
from navyk.core.problem import SKIPPED
from navyk.core.result import Ok, err
from navyk.ports.evaluator import EvalRequest


def _pending(deps: Deps) -> list[dict[str, object]]:
    entries = deps.ledger.entries()
    done = {e.get("eval_of") for e in entries if e.get("action") == "eval"}
    return [e for e in entries if e.get("eval_pending") and e.get("id") not in done]


def run_pending(deps: Deps, renew: Callable[[], None] = lambda: None) -> list[str]:
    """Evaluates each created skill that has cases and no result yet, one line per skill.

    The caller holds the pass lock and `renew` keeps it fresh before each long eval.
    """
    s = deps.settings
    policy = s.string("policy.evals")
    lines: list[str] = []
    if policy == "off":
        return lines
    for entry in _pending(deps):
        skill_dir = parent(str(entry["target"]))
        if not deps.fs.is_dir(skill_dir):
            continue
        renew()
        result = deps.evaluator.evaluate(
            EvalRequest(
                s.string("review.claude_command"),
                skill_dir,
                s.string("review.model"),
                s.number("evals.runs"),
                s.ratio("evals.max_cost_usd"),
                s.number("evals.timeout_seconds"),
                deps.env.all(),
            )
        )
        if result.verdict == UNKNOWN and result.detail:
            problems.record(
                deps,
                "eval",
                err(ErrorCode.EVAL_FAILED, skill=entry["label"]).failure,
                subject=str(entry["label"]),
                outcome=SKIPPED,
            )
        deps.ledger.append(
            {
                "at": deps.now_iso(),
                "action": "eval",
                "eval_of": entry["id"],
                "label": entry["label"],
                "project": entry["project"],
                "verdict": result.verdict,
                "delta": result.delta,
                "detail": result.detail,
                "source": "eval",
            }
        )
        lines.append(f"{entry['label']}: {result.verdict}")
        if should_archive(policy, result.verdict):
            plan = prepare_archive(deps, str(entry["project"]), str(entry["label"]))
            if isinstance(plan, Ok):
                commit(
                    deps, plan.value, CommitMeta(str(entry["project"]), Provenance(source="eval"))
                )
    return lines


def verdicts(deps: Deps, project: str) -> dict[str, str]:
    """The newest eval verdict of each skill of the project that has a result."""
    return {
        str(e.get("label")): str(e.get("verdict"))
        for e in deps.ledger.entries()
        if e.get("action") == "eval" and e.get("project") == project
    }
