# SPDX-License-Identifier: MIT
"""`navyk log`: reads the records of navyk and merges them into one timeline. Never writes.

Every file is read from its end, at most `timeline.read_bytes` bytes, so a huge file cannot make
the command slow. A row that cannot be read is skipped and counted.
"""

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.paths import join
from navyk.core.result import Ok, Result, err
from navyk.core.timeline import Event, Selection, parse_since, select
from navyk.core.timeline_rows import (
    from_ledger,
    from_problem,
    from_queue,
    from_reviewed,
    from_staged,
)
from navyk.ports.errors import PortError

_ITEM = "item.json"
_ITEM_ID = re.compile(r"[0-9a-f]{8}")
type Convert = Callable[[Mapping[str, Any]], Event | None]


@dataclass(frozen=True)
class Timeline:
    events: tuple[Event, ...]
    skipped: int
    cut: bool
    since: str


@dataclass(frozen=True)
class Options:
    since: str = ""
    session: str = ""
    kind: str = ""
    limit: int = 0


@dataclass
class _Tally:
    events: list[Event]
    skipped: int = 0
    cut: bool = False


def _rows(deps: Deps, path: str, budget: int, tally: _Tally) -> tuple[list[str], int]:
    """The complete lines of the last `budget` bytes of a file, and the bytes that took."""
    size = deps.fs.size(path)
    if size is None:
        return [], 0
    try:
        text = deps.fs.read_tail(path, budget)
    except PortError:
        tally.skipped += 1
        return [], size
    if size > budget:
        tally.cut = True
        text = text.partition("\n")[2]  # the first line starts before the cut
    return [line for line in text.split("\n") if line.strip()], min(size, budget)


def _convert(lines: list[str], convert: Convert, tally: _Tally) -> None:
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            tally.skipped += 1
            continue
        event = convert(row) if isinstance(row, dict) else None
        if event is None:
            tally.skipped += 1
        else:
            tally.events.append(event)


def _file(deps: Deps, path: str, convert: Convert, tally: _Tally) -> None:
    lines, _ = _rows(deps, path, deps.settings.number("timeline.read_bytes"), tally)
    _convert(lines, convert, tally)


def _problems(deps: Deps, tally: _Tally) -> None:
    """The live problem log, then its rotated files while the byte budget lasts."""
    name = deps.settings.string("files.problems")
    left = deps.settings.number("timeline.read_bytes")
    for suffix in ("", *(f".{i}" for i in range(1, deps.settings.number("logs.keep") + 1))):
        if left <= 0:
            return
        lines, used = _rows(deps, join(deps.paths.logs, name + suffix), left, tally)
        _convert(lines, from_problem, tally)
        left -= used


def _staged(deps: Deps, tally: _Tally) -> set[str]:
    """The staged items on disk, newest names last. Returns their ids."""
    seen: set[str] = set()
    names = [n for n in deps.fs.list_dir(deps.paths.staged) if _ITEM_ID.fullmatch(n)]
    for name in names[-deps.settings.number("timeline.staged_max") :]:
        path = join(deps.paths.staged, name, _ITEM)
        if not deps.fs.is_file(path):
            continue
        seen.add(name)
        size = deps.fs.size(path) or 0
        if size > deps.settings.number("timeline.read_bytes"):
            tally.skipped += 1
            continue
        _convert([_one_line(deps, path)], from_staged, tally)
    return seen


def _one_line(deps: Deps, path: str) -> str:
    try:
        return deps.fs.read_text(path)
    except PortError:
        return "?"


def _queue(deps: Deps, tally: _Tally) -> None:
    for row in deps.queue.rows():
        event = from_queue(row)
        if event is None:
            tally.skipped += 1
        else:
            tally.events.append(event)


def gather(deps: Deps, options: Options) -> Result[Timeline]:
    now = deps.clock.now()
    since = parse_since(options.since, now) if options.since else None
    if options.since and since is None:
        return err(ErrorCode.LOG_SINCE, since=options.since)
    tally = _Tally([])
    _file(deps, deps.paths.ledger, from_ledger, tally)
    _file(deps, deps.paths.reviewed, from_reviewed, tally)
    _problems(deps, tally)
    staged = _staged(deps, tally)
    tally.events = [
        e for e in tally.events if e.key != "timeline.staged_ledger" or e.params["id"] not in staged
    ]
    _queue(deps, tally)
    limit = options.limit or deps.settings.number("timeline.default_limit")
    picked = select(tally.events, Selection(since, options.session, options.kind, limit))
    return Ok(Timeline(tuple(picked), tally.skipped, tally.cut, since.isoformat() if since else ""))
