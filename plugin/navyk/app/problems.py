# SPDX-License-Identifier: MIT
"""The problem record: one row for every problem of a background pass, kept in the logs folder.

A row holds codes, ids, counts and names. It never holds transcript text, skill content or a
secret: parameters that are not short and plain are replaced, and the rest passes the redactor.
"""

import json
from collections.abc import Mapping
from datetime import datetime, timedelta

from navyk.app.deps import Deps
from navyk.app.notify import Notifier
from navyk.app.rulesets import redactor
from navyk.core.codes import ErrorCode
from navyk.core.problem import GIVEN_UP, RETRY, Problem, safe_value, stage_of
from navyk.core.result import Failure, Ok

_REPLACED = "-"


def _clean(deps: Deps, params: Mapping[str, object]) -> dict[str, str]:
    net = redactor(deps.settings)
    out: dict[str, str] = {}
    for key, value in params.items():
        text = str(value)
        shown = text if safe_value(text) else _REPLACED
        out[key] = net.value.apply(shown) if isinstance(net, Ok) else shown
    return out


def _file(deps: Deps) -> str:
    return deps.settings.string("files.problems")


def rows(deps: Deps) -> list[Problem]:
    """Every readable row, oldest first. A damaged line is skipped."""
    found: list[Problem] = []
    for line in deps.logs.read(_file(deps)).split("\n"):
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = Problem.from_json(data) if isinstance(data, dict) else None
        if item is not None:
            found.append(item)
    return found


def record(  # noqa: PLR0913 - a row is these fields, every call names the ones it knows
    deps: Deps,
    kind: str,
    failure: Failure | ErrorCode,
    *,
    session: str = "",
    stage: str = "",
    attempt: int = 0,
    outcome: str = RETRY,
    subject: str = "",
    once: bool = False,
) -> None:
    """Appends one row. With `once`, the same problem for the same subject is written one time."""
    code = failure.code if isinstance(failure, Failure) else failure
    params = failure.params if isinstance(failure, Failure) else {}
    item = Problem(
        at=deps.now_iso(),
        kind=kind,
        stage=stage or stage_of(code),
        code=str(code),
        message=deps.catalog.message(str(code), _clean(deps, params)),
        session=session,
        attempt=attempt,
        outcome=outcome,
        subject=_clean(deps, {"s": subject})["s"] if subject else "",
    )
    if once and any(_same(item, old) for old in rows(deps)):
        return
    deps.logs.append(_file(deps), json.dumps(item.to_json(), ensure_ascii=False) + "\n")
    if outcome == GIVEN_UP:
        Notifier(deps.logs, deps.clock, deps.settings).problem(item.code, item.stage, item.subject)


def _same(a: Problem, b: Problem) -> bool:
    return (a.kind, a.stage, a.code, a.session, a.subject) == (
        b.kind,
        b.stage,
        b.code,
        b.session,
        b.subject,
    )


def recent(deps: Deps, days: int | None = None) -> list[Problem]:
    window = timedelta(
        days=days if days is not None else deps.settings.number("problems.recent_days")
    )
    cutoff = deps.clock.now() - window
    kept: list[Problem] = []
    for item in rows(deps):
        try:
            at = datetime.fromisoformat(item.at)
        except ValueError:
            continue
        if at >= cutoff:
            kept.append(item)
    return kept
