# SPDX-License-Identifier: MIT
"""`navyk apply-curator --dry-run`: what the curator would do now. Reads, never writes."""

from navyk.app import drafts as drafts_service
from navyk.app.curator import run_archive
from navyk.app.deps import Deps
from navyk.app.planning import prepare
from navyk.core.models import Proposal, Provenance
from navyk.core.paths import slug
from navyk.core.result import Err, Ok


def _draft_line(deps: Deps, project: str, p: Proposal) -> str:
    """The kind and the skill of a draft, and whether the writer can plan it. Never its text."""
    msg = deps.catalog.msg
    planned = prepare(deps, project, p, Provenance(source="curator"))
    state = (
        msg("curator.draft_ok")
        if isinstance(planned, Ok)
        else msg("curator.draft_refused", code=planned.failure.code)
    )
    sources = msg("curator.draft_sources", names=", ".join(p.from_skills)) if p.from_skills else ""
    return msg("curator.would_draft", kind=p.kind, name=p.skill, sources=sources, state=state)


def dry_run(deps: Deps, project: str) -> list[str]:
    """The archive decisions and the drafts that wait, with nothing changed.

    The writer may still refuse or hold a draft for the owner when it really judges it: this
    plans each draft but does not run the checks that need the session or the owner.
    """
    run = run_archive(deps, project, dry_run=True)
    folder = drafts_service.folder_for(deps, f"curate-{slug(project)}")
    found = drafts_service.read_drafts(deps, folder)
    drafts = [
        _draft_line(deps, project, item.value) for item in found.proposals if isinstance(item, Ok)
    ]
    refused = [
        deps.catalog.msg(
            "curator.would_draft", kind="-", name="-", sources="", state=item.failure.code
        )
        for item in found.proposals
        if isinstance(item, Err)
    ]
    body = [*run.lines, *drafts, *refused]
    header = deps.catalog.msg("curator.dry_header")
    return [header, *(body or [deps.catalog.msg("curator.dry_nothing")])]
