# SPDX-License-Identifier: MIT
"""`navyk recall`: search past sessions, index them, forget them, show the state."""

import argparse
import json
from typing import TextIO

from navyk.app import recall_browse, recall_index, recall_search
from navyk.app.deps import Deps
from navyk.app.recall_search import Found
from navyk.core.result import Err, Ok, Result

_SHOW_WORDS = 2  # `show` and the session id


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """One word that names a subcommand runs it. Anything else is the query."""
    parser.add_argument("words", nargs="*")
    parser.add_argument("--all", action="store_true", help="index: read every session again")
    parser.add_argument("--project", default="", help="search or forget: one project only")
    parser.add_argument("--since", default="", help="search: sessions from this day, YYYY-MM-DD")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--around", default="", help="show: a passage number or session#number")
    parser.add_argument("--window", type=int, default=None, help="show: passages on each side")
    parser.add_argument("--json", action="store_true")


def _search_text(deps: Deps, found: Found) -> str:
    msg = deps.catalog.msg
    lines = [msg("recall.data_notice")]
    if not found.fts5:
        lines.append(msg("recall.fallback_note"))
    for item in found.shown:
        flags = msg("recall.flag_tainted") if item.tainted else ""
        lines.append(
            msg(
                "recall.hit",
                day=item.day,
                project=item.project,
                session=item.session_id,
                passage=item.passage,
                flags=flags,
            )
        )
        lines.append("    " + item.snippet)
    if not found.shown:
        lines.append(msg("recall.none"))
    return "\n".join(lines) + "\n"


def _search_json(deps: Deps, found: Found) -> str:
    document = {
        "notice": deps.catalog.msg("recall.data_notice"),
        "fts5": found.fts5,
        "results": [
            {
                "day": i.day,
                "project": i.project,
                "session": i.session_id,
                "passage": i.passage,
                "tainted": i.tainted,
                "snippet": i.snippet,
                "withheld": i.withheld,
            }
            for i in found.shown
        ],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _search(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    found = recall_search.search(
        deps, " ".join(args.words), project=args.project, since=args.since, limit=args.limit
    )
    if isinstance(found, Err):
        return found
    out.write((_search_json if args.json else _search_text)(deps, found.value))
    return Ok(None)


def _show_text(deps: Deps, found: recall_browse.Browsed) -> str:
    msg = deps.catalog.msg
    flags = msg("recall.flag_tainted") if found.tainted else ""
    numbers = [p.number for p in found.passages]
    lines = [
        msg("recall.data_notice"),
        msg(
            "recall.show_header",
            day=found.day,
            project=found.project,
            session=found.session_id,
            first=numbers[0] if numbers else 0,
            last=numbers[-1] if numbers else 0,
            total=found.total,
            flags=flags,
        ),
    ]
    roles = {"user": msg("recall.show_role_user"), "assistant": msg("recall.show_role_assistant")}
    for p in found.passages:
        mark = msg("recall.show_here" if p.number == found.around else "recall.show_elsewhere")
        lines.append(
            msg(
                "recall.show_line",
                mark=mark,
                number=p.number,
                role=roles.get(p.role, p.role),
                text=p.text,
            )
        )
    return "\n".join(lines) + "\n"


def _show_json(deps: Deps, found: recall_browse.Browsed) -> str:
    document = {
        "notice": deps.catalog.msg("recall.data_notice"),
        "day": found.day,
        "project": found.project,
        "session": found.session_id,
        "tainted": found.tainted,
        "total": found.total,
        "around": found.around,
        "passages": [
            {"number": p.number, "role": p.role, "text": p.text, "withheld": p.withheld}
            for p in found.passages
        ],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _show(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    found = recall_browse.show(deps, args.words[1], around=args.around, window=args.window)
    if isinstance(found, Err):
        return found
    out.write((_show_json if args.json else _show_text)(deps, found.value))
    return Ok(None)


def _index(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    run = recall_index.index_pending(deps, everything=args.all)
    if isinstance(run, Err):
        return run
    r = run.value
    out.write(
        deps.catalog.msg(
            "recall.indexed",
            indexed=r.indexed,
            skipped=r.skipped,
            failed=r.failed,
            remaining=r.remaining,
        )
        + "\n"
    )
    return Ok(None)


def _forget(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = recall_search.forget(deps, args.project)
    if isinstance(done, Err):
        return done
    key = "recall.forgot_project" if args.project else "recall.forgot_all"
    out.write(deps.catalog.msg(key, count=done.value, project=args.project) + "\n")
    return Ok(None)


def _status(deps: Deps, _args: argparse.Namespace, out: TextIO) -> Result[None]:
    msg, found = deps.catalog.msg, recall_search.status(deps)
    out.write(
        msg("recall.status_state", state=msg("recall.on" if found.enabled else "recall.off")) + "\n"
    )
    if found.stats is None:
        out.write(msg("recall.status_broken", detail=found.problem) + "\n")
        return Ok(None)
    stats = found.stats
    out.write(
        msg(
            "recall.status_index", path=found.path, sessions=stats.sessions, passages=stats.passages
        )
        + "\n"
    )
    out.write(
        msg("recall.status_search", how=msg("recall.fts5" if stats.fts5 else "recall.scan")) + "\n"
    )
    return Ok(None)


def run(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    if args.words[:1] == ["show"] and len(args.words) == _SHOW_WORDS:
        return _show(deps, args, out)
    word = args.words[0] if len(args.words) == 1 else ""
    handlers = {"index": _index, "forget": _forget, "status": _status}
    return handlers.get(word, _search)(deps, args, out)
