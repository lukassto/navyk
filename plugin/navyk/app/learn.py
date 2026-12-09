# SPDX-License-Identifier: MIT
"""Learning from a directory, a notes file or the conversation, at the owner's request.

The model writes a draft. The same judge, scan, lint, evidence check and ledger as for a review
decide on it. Nothing here writes a skill itself.
"""

from dataclasses import dataclass, replace

from navyk.app import drafts as drafts_service
from navyk.app import problems, queueing
from navyk.app.deps import Deps
from navyk.app.pipeline import Context, Outcome, process
from navyk.app.session_data import SessionData, assemble, read_lines
from navyk.core import learn as rules
from navyk.core.codes import ErrorCode
from navyk.core.models import CLEAN, TAINTED, Provenance, QueueRow
from navyk.core.paths import join, slug
from navyk.core.problem import GIVEN_UP
from navyk.core.result import Err, Failure, Ok, Result, err
from navyk.core.transcript import entries

SOURCE = "learn"


@dataclass(frozen=True)
class Prepared:
    folder: str
    calls: int
    requests: int
    sources: tuple[str, ...]  # outside content the session already used


def drafts_folder(deps: Deps, session: str) -> str:
    return drafts_service.folder_for(deps, f"learn-{session}")


def _transcript(deps: Deps, project: str, session: str) -> str | None:
    """The transcript of a session of this project, found by its id and never by a path."""
    if not rules.valid_session_id(session):
        return None
    prefix = slug(project)
    for folder in deps.fs.list_dir(deps.paths.projects):
        path = join(deps.paths.projects, folder, f"{session}.jsonl")
        if folder.startswith(prefix) and deps.fs.is_file(path):
            return path
    return None


def _load(
    deps: Deps, project: str, session: str, sources: tuple[str, ...]
) -> Result[tuple[SessionData, int, bool]]:
    """Session facts with the owner's learn requests added, and whether a source is outside."""
    path = _transcript(deps, project, session)
    lines = read_lines(deps, path) if path else None
    if path is None or not isinstance(lines, Ok):
        return err(ErrorCode.LEARN_SESSION, session=session)
    parsed = list(entries(lines.value))
    row = QueueRow(session, project, path, 0, deps.now_iso(), cwd=project)
    data = assemble(deps, row, [], parsed, record=False)
    requests = rules.owner_requests(parsed, deps.settings.words("learn.command_names"))
    owner = "\n".join(filter(None, [data.facts.owner_text, *requests]))
    home = deps.env.home()
    trusted = tuple(
        home + r[1:] if r.startswith("~") else r for r in deps.settings.words("taint.trusted_roots")
    )
    inside = (project, deps.fs.resolve(project), *trusted, *(deps.fs.resolve(r) for r in trusted))
    away = any(
        rules.outside(deps.fs.resolve(_absolute(deps, project, src)), project, inside, home)
        for src in sources
    )
    return Ok((replace(data, facts=replace(data.facts, owner_text=owner)), len(requests), away))


def _absolute(deps: Deps, project: str, path: str) -> str:
    home = deps.env.home()
    full = home + path[1:] if path.startswith("~") else path
    return full if full.startswith("/") else join(project, full)


def prepare(deps: Deps, session: str) -> Result[Prepared]:
    """Empties the drafts folder for a fresh draft and reports what the session shows so far."""
    project = queueing.project_of(deps, {})
    loaded = _load(deps, project, session, ())
    if not isinstance(loaded, Ok):
        return loaded
    data, requests, _ = loaded.value
    folder = drafts_folder(deps, session)
    drafts_service.clear(deps, folder)
    return Ok(Prepared(folder, data.facts.tool_calls, requests, data.facts.untrusted))


def _refuse(deps: Deps, ctx: Context, label: str, failure: Failure) -> Outcome:
    ledger_id = deps.ledger.append(
        {
            "at": deps.now_iso(),
            "action": "reject",
            "label": label,
            "project": ctx.project,
            "provenance": ctx.prov.taint,
            "session": ctx.prov.session,
            "source": SOURCE,
            "code": str(failure.code),
            "params": dict(failure.params),
        }
    )
    problems.record(deps, "review", failure, session=ctx.prov.session, outcome=GIVEN_UP)
    return Outcome("rejected", label, ledger_id, failure=failure)


def apply(deps: Deps, session: str, sources: tuple[str, ...]) -> Result[tuple[Outcome, ...]]:
    """Judges every draft of the session's learn folder, then clears the folder."""
    project = queueing.project_of(deps, {})
    loaded = _load(deps, project, session, sources)
    if not isinstance(loaded, Ok):
        return loaded
    data, _, away = loaded.value
    taint = TAINTED if data.facts.tainted or away else CLEAN
    ctx = Context(project, Provenance(taint, session, SOURCE), data.facts, data.ground, seals={})
    folder = drafts_folder(deps, session)
    outcomes: list[Outcome] = []
    for item in drafts_service.read_drafts(deps, folder).proposals:
        if isinstance(item, Err):
            outcomes.append(_refuse(deps, ctx, "", item.failure))
            continue
        refused = rules.check_draft(
            item.value,
            data.facts.owner_text,
            sourced=bool(sources),
            min_chars=deps.settings.number("evidence.min_chars"),
        )
        if refused:
            outcomes.append(_refuse(deps, ctx, item.value.skill, refused.failure))
        else:
            outcomes.append(process(deps, item.value, ctx))
    drafts_service.clear(deps, folder)
    return Ok(tuple(outcomes))
