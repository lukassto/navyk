# SPDX-License-Identifier: MIT
"""Turns the drafts of one review into ledger entries. The writer decides on each."""

from dataclasses import dataclass

from navyk.app import drafts as drafts_service
from navyk.app import problems
from navyk.app.deps import Deps
from navyk.app.pipeline import Context, Outcome, process
from navyk.app.rule_votes import record_votes
from navyk.core.problem import GIVEN_UP
from navyk.core.result import Err, Ok


@dataclass(frozen=True)
class Applied:
    outcomes: tuple[Outcome, ...]
    votes: int


def apply_drafts(deps: Deps, folder: str, ctx: Context) -> Applied:
    """Judges every draft in the folder against the context, then clears the folder."""
    found = drafts_service.read_drafts(deps, folder)
    outcomes: list[Outcome] = []
    for item in found.proposals:
        if isinstance(item, Ok):
            outcomes.append(process(deps, item.value, ctx))
        elif isinstance(item, Err):
            ledger_id = deps.ledger.append(
                {
                    "at": deps.now_iso(),
                    "action": "reject",
                    "label": "",
                    "project": ctx.project,
                    "session": ctx.prov.session,
                    "code": str(item.failure.code),
                    "params": dict(item.failure.params),
                    "source": ctx.prov.source,
                }
            )
            problems.record(
                deps, "review", item.failure, session=ctx.prov.session, outcome=GIVEN_UP
            )
            outcomes.append(Outcome("rejected", "", ledger_id, failure=item.failure))
    votes = record_votes(deps, ctx.project, found.votes, ctx.facts, ctx.prov.session)
    drafts_service.clear(deps, folder)
    return Applied(tuple(outcomes), votes)
