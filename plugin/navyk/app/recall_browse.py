# SPDX-License-Identifier: MIT
"""`navyk recall show`: a bounded window of stored passages of one session.

Only the redacted index text is read, never the transcript. Every passage is cut to a bound and
passes the same scan as a search snippet before it is shown.
"""

import re
from dataclasses import dataclass

from navyk.app.deps import Deps
from navyk.app.recall_index import require_on
from navyk.core.codes import ErrorCode
from navyk.core.recall import ELLIPSIS, RecallWindow, parse_around, window_bounds
from navyk.core.recall_guard import check_snippet
from navyk.core.result import Ok, Result, err
from navyk.core.scan import compile_patterns, neutralize
from navyk.ports.errors import PortError


@dataclass(frozen=True)
class ShownPassage:
    number: int
    role: str
    text: str
    withheld: bool


@dataclass(frozen=True)
class Browsed:
    day: str
    project: str
    session_id: str
    tainted: bool
    total: int
    around: int | None
    passages: tuple[ShownPassage, ...]


def _shown(
    deps: Deps, found: RecallWindow, patterns: tuple[re.Pattern[str], ...]
) -> tuple[ShownPassage, ...]:
    limit = deps.settings.number("recall.show_passage_chars")
    shown = []
    for p in found.passages:
        cut = p.text if len(p.text) <= limit else p.text[:limit] + " " + ELLIPSIS
        checked = check_snippet(cut, patterns)
        if not checked.withheld:
            body = checked.text
        elif checked.hidden:
            body = deps.catalog.msg("recall.withheld_hidden", chars=", ".join(checked.hidden))
        else:
            body = deps.catalog.msg("recall.withheld_injection")
        shown.append(ShownPassage(p.number, neutralize(p.role), body, checked.withheld))
    return tuple(shown)


def _fetch(
    deps: Deps, session: str, around: str, size: int
) -> Result[tuple[RecallWindow, int | None]]:
    """The window of stored passages and the passage it centres on, if one was asked for."""
    try:
        head = deps.recall.window(session, 1, 0)  # the size of the session, no passages
        if head is None or head.total == 0:
            return err(ErrorCode.RECALL_SESSION, session=neutralize(session))
        wanted = parse_around(around, session) if around else None
        if around and (wanted is None or wanted > head.total):
            return err(
                ErrorCode.RECALL_AROUND,
                around=neutralize(around),
                session=neutralize(session),
                total=head.total,
            )
        found = deps.recall.window(session, *window_bounds(head.total, wanted, size))
    except PortError as error:
        return err(ErrorCode.RECALL_INDEX, detail=error)
    if found is None:
        return err(ErrorCode.RECALL_SESSION, session=neutralize(session))
    return Ok((found, wanted))


def show(
    deps: Deps, session: str, *, around: str = "", window: int | None = None
) -> Result[Browsed]:
    off = require_on(deps)
    if off:
        return off
    s = deps.settings
    patterns = compile_patterns(s.words("scan.injection_patterns"))
    if not isinstance(patterns, Ok):
        return patterns
    asked = s.number("recall.show_window") if window is None else window
    fetched = _fetch(deps, session, around, min(max(asked, 0), s.number("recall.show_window_max")))
    if not isinstance(fetched, Ok):
        return fetched
    found, wanted = fetched.value
    return Ok(
        Browsed(
            found.day,
            neutralize(found.project),
            neutralize(found.session_id),
            found.tainted,
            found.total,
            wanted,
            _shown(deps, found, patterns.value),
        )
    )
