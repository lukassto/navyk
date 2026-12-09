# SPDX-License-Identifier: MIT
"""Searching, forgetting and reporting on the recall index. Results are scanned on the way out."""

from dataclasses import dataclass

from navyk.app.deps import Deps
from navyk.app.recall_index import require_on
from navyk.core.codes import ErrorCode
from navyk.core.recall import RecallQuery, RecallStats, terms_of, valid_day
from navyk.core.recall_guard import check_snippet
from navyk.core.result import Ok, Result, err
from navyk.core.scan import compile_patterns, neutralize
from navyk.ports.errors import PortError


@dataclass(frozen=True)
class Shown:
    day: str
    project: str
    session_id: str
    tainted: bool
    snippet: str
    withheld: bool
    passage: int = 0


@dataclass(frozen=True)
class Found:
    shown: tuple[Shown, ...]
    fts5: bool


@dataclass(frozen=True)
class Status:
    enabled: bool
    stats: RecallStats | None
    path: str
    problem: str = ""


def _withheld(deps: Deps, hidden: tuple[str, ...]) -> str:
    """The placeholder names the kind of finding, never the text that triggered it."""
    if hidden:
        return deps.catalog.msg("recall.withheld_hidden", chars=", ".join(hidden))
    return deps.catalog.msg("recall.withheld_injection")


def search(
    deps: Deps, text: str, *, project: str = "", since: str = "", limit: int | None = None
) -> Result[Found]:
    off = require_on(deps)
    if off:
        return off
    s = deps.settings
    terms = terms_of(text, s.number("recall.max_query_terms"))
    if not terms:
        return err(ErrorCode.RECALL_QUERY)
    if since and not valid_day(since):
        return err(ErrorCode.RECALL_SINCE, since=since)
    patterns = compile_patterns(s.words("scan.injection_patterns"))
    if not isinstance(patterns, Ok):
        return patterns
    asked = s.number("recall.default_limit") if limit is None else limit
    wanted = min(max(asked, 1), s.number("recall.max_limit"))
    try:
        hits = deps.recall.search(RecallQuery(terms, project, since, wanted))
        fts5 = deps.recall.stats().fts5
    except PortError as error:
        return err(ErrorCode.RECALL_INDEX, detail=error)
    shown = []
    for hit in hits:
        checked = check_snippet(hit.snippet, patterns.value)
        body = _withheld(deps, checked.hidden) if checked.withheld else checked.text
        shown.append(
            Shown(
                hit.day,
                neutralize(hit.project),
                neutralize(hit.session_id),
                hit.tainted,
                body,
                checked.withheld,
                hit.passage,
            )
        )
    return Ok(Found(tuple(shown), fts5))


def forget(deps: Deps, project: str) -> Result[int]:
    """Always allowed, also while recall is off: deleting stored text needs no opt-in."""
    try:
        return Ok(deps.recall.forget(project))
    except PortError as error:
        return err(ErrorCode.RECALL_INDEX, detail=error)


def status(deps: Deps) -> Status:
    enabled = deps.settings.flag("recall.enabled")
    try:
        return Status(enabled, deps.recall.stats(), deps.paths.recall)
    except PortError as error:
        return Status(enabled, None, deps.paths.recall, str(error))
