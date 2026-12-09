# SPDX-License-Identifier: MIT
"""`navyk log`: one timeline of what navyk did, read only."""

import argparse
import json
from typing import TextIO

from navyk.app import timeline
from navyk.app.deps import Deps
from navyk.core.result import Err, Ok, Result
from navyk.core.timeline import KINDS, Event, short

_WHEN = "%Y-%m-%d %H:%M"


def _positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(text)
    return value


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--since", default="", help="today, a span like 7d, or a date YYYY-MM-DD")
    parser.add_argument("--session", default="", help="only one session, by its id or the start")
    parser.add_argument("--kind", default="", choices=("", *KINDS))
    parser.add_argument("--limit", type=_positive, default=0, help="how many of the newest events")
    parser.add_argument("--json", action="store_true")


def _text(deps: Deps, event: Event) -> str:
    text = deps.catalog.msg(event.key, **event.params)
    return f"{text} {deps.catalog.msg(event.note, **event.note_params)}" if event.note else text


def _json(deps: Deps, found: timeline.Timeline) -> str:
    document = {
        "since": found.since or None,
        "skipped": found.skipped,
        "cut": found.cut,
        "events": [
            {
                "at": e.at.isoformat(),
                "kind": e.kind,
                "session": e.session,
                "message": _text(deps, e),
                "code": e.code or None,
            }
            for e in found.events
        ],
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def _lines(deps: Deps, found: timeline.Timeline, args: argparse.Namespace) -> list[str]:
    msg = deps.catalog.msg
    zone = deps.clock.now().tzinfo
    lines = [
        msg(
            "timeline.line",
            at=e.at.astimezone(zone).strftime(_WHEN),
            kind=e.kind,
            session=short(e.session),
            text=_text(deps, e),
        )
        + (msg("timeline.code", code=e.code) if e.code else "")
        for e in found.events
    ]
    if not lines:
        lines.append(
            msg("timeline.empty_since", since=args.since) if args.since else msg("timeline.empty")
        )
    if found.cut:
        lines.append(msg("timeline.cut", bytes=deps.settings.number("timeline.read_bytes")))
    if found.skipped:
        lines.append(msg("timeline.skipped", count=found.skipped))
    return lines


def run(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    options = timeline.Options(args.since, args.session, args.kind, args.limit)
    found = timeline.gather(deps, options)
    if isinstance(found, Err):
        return found
    if args.json:
        out.write(_json(deps, found.value))
    else:
        out.writelines(line + "\n" for line in _lines(deps, found.value, args))
    return Ok(None)
