# SPDX-License-Identifier: MIT
"""Routes a proposal to the planner of its kind."""

from navyk.app.deps import Deps
from navyk.app.memory_plan import prepare_memory
from navyk.app.skill_plan import prepare_skill
from navyk.core.models import Proposal, Provenance
from navyk.core.plan import Plan
from navyk.core.result import Result


def prepare(deps: Deps, project: str, p: Proposal, prov: Provenance) -> Result[Plan]:
    if p.kind == "memory":
        return prepare_memory(deps, project, p, prov)
    return prepare_skill(deps, project, p, prov)
